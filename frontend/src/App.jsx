// File: src/App.jsx
import { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import api, { getErrorMessage } from './services/api';
import {
  buildDashboardData,
  emptyData,
  loadOverlay,
  saveOverlay,
  todayLimitField,
} from './services/ogkAdapter';
import ParentPortal from './ParentPortal';

const POLL_INTERVAL_MS = 10000;
const TOAST_COOLDOWN_MS = 800;

export default function App() {
  const [accessToken, setAccessToken] = useState(() => localStorage.getItem('access_token') || '');
  const [raw, setRaw] = useState({
    profile: null,
    policy: null,
    daySummary: null,
    weekSummary: null,
    audit: null,
  });
  const [pairing, setPairing] = useState(null);
  const [isLocked, setIsLocked] = useState(false);
  const [overlayTick, setOverlayTick] = useState(0);
  const [toast, setToast] = useState(null);

  const pendingPatchRef = useRef({});
  const patchTimerRef = useRef(null);
  const isSavingPolicyRef = useRef(false);

  // Refs quản lý chống spam click & chống chồng chéo thông báo
  const toastTimerRef = useRef(null);
  const lastToastRef = useRef({ text: '', type: '', time: 0 });
  const reviewingReqIdsRef = useRef(new Set());
  const isTogglingLockRef = useRef(false);
  const isGeneratingOtpRef = useRef(false);

  const dismissToast = useCallback(() => {
    clearTimeout(toastTimerRef.current);
    setToast(null);
  }, []);

  const showToast = useCallback((text, type = 'info') => {
    if (!text) return;
    const now = Date.now();
    const last = lastToastRef.current;

    // Bỏ qua nếu cùng một thông báo bị kích hoạt liên tục do spam click
    if (last.text === text && last.type === type && now - last.time < TOAST_COOLDOWN_MS) {
      return;
    }

    lastToastRef.current = { text, type, time: now };
    clearTimeout(toastTimerRef.current);
    setToast({ text, type, id: now });

    toastTimerRef.current = setTimeout(() => {
      setToast(null);
    }, 3500);
  }, []);

  useEffect(() => {
    return () => clearTimeout(toastTimerRef.current);
  }, []);

  const childId = raw.profile?.children?.[0]?.id ?? null;

  const clearSession = useCallback(() => {
    clearTimeout(patchTimerRef.current);
    pendingPatchRef.current = {};
    isSavingPolicyRef.current = false;
    reviewingReqIdsRef.current.clear();
    isTogglingLockRef.current = false;
    isGeneratingOtpRef.current = false;
    localStorage.removeItem('access_token');
    localStorage.removeItem('csrf_token');
    setAccessToken('');
    setRaw({ profile: null, policy: null, daySummary: null, weekSummary: null, audit: null });
    setPairing(null);
  }, []);

  // Tải toàn bộ dữ liệu của Phụ huynh & hồ sơ con đầu tiên từ OGK-Server
  const loadAll = useCallback(async () => {
    if (!localStorage.getItem('access_token')) return;
    try {
      const { data: profile } = await api.get('/auth/me');
      const child = profile.children?.[0];
      if (!child) {
        setRaw({ profile, policy: null, daySummary: null, weekSummary: null, audit: null });
        return;
      }
      const [policy, daySummary, weekSummary, audit] = await Promise.all([
        api.get(`/policy/${child.id}`).then((r) => r.data),
        api.get(`/reports/${child.id}/summary`, { params: { period: 'day' } }).then((r) => r.data),
        api.get(`/reports/${child.id}/summary`, { params: { period: 'week' } }).then((r) => r.data),
        api.get(`/audit/${child.id}`, { params: { page: 1, limit: 50 } }).then((r) => r.data),
      ]);
      setRaw((prev) => ({
        profile,
        // Giữ bản nháp chính sách khi đang debounce hoặc đang gọi PUT để thanh trượt không bị nhảy ngược
        policy:
          Object.keys(pendingPatchRef.current).length || isSavingPolicyRef.current
            ? prev.policy || policy
            : policy,
        daySummary,
        weekSummary,
        audit,
      }));
    } catch (err) {
      if (err?.response?.status === 401) {
        clearSession();
        showToast('Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại.', 'error');
      } else {
        showToast(getErrorMessage(err), 'error');
      }
    }
  }, [clearSession, showToast]);

  useEffect(() => {
    if (!accessToken) return undefined;
    const firstLoad = setTimeout(loadAll, 0);
    const timer = setInterval(loadAll, POLL_INTERVAL_MS);
    return () => {
      clearTimeout(firstLoad);
      clearInterval(timer);
      clearTimeout(patchTimerRef.current);
    };
  }, [accessToken, loadAll]);

  const data = useMemo(
    () => (raw.profile ? buildDashboardData({ ...raw, pairing, isLocked }) : emptyData),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [raw, pairing, isLocked, overlayTick]
  );

  const updateOverlay = useCallback(
    (mutator) => {
      if (!childId) return;
      const overlay = loadOverlay(childId);
      mutator(overlay);
      saveOverlay(childId, overlay);
      setOverlayTick((n) => n + 1);
    },
    [childId]
  );

  // ===== AUTH =====
  const handleLogin = async (email, password) => {
    try {
      const { data: res } = await api.post('/auth/login', { email, password });
      localStorage.setItem('access_token', res.access_token);
      localStorage.setItem('csrf_token', res.csrf_token);
      setAccessToken(res.access_token);
      showToast(`Xin chào ${res.user.full_name}!`, 'success');
      return { ok: true };
    } catch (err) {
      return { ok: false, message: getErrorMessage(err) };
    }
  };

  const handleRegister = async (fullName, email, password) => {
    try {
      await api.post('/auth/register', { full_name: fullName, email, password });
    } catch (err) {
      return { ok: false, message: getErrorMessage(err) };
    }
    return handleLogin(email, password);
  };

  const handleLogout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // Phiên có thể đã hết hạn, vẫn xóa token cục bộ
    }
    clearSession();
    showToast('Đã đăng xuất tài khoản.', 'info');
  };

  // ===== POLICY (PUT /policy/{child_id}) =====
  const flushPolicyPatch = async (targetChildId) => {
    const activeChildId = targetChildId ?? childId;
    if (!activeChildId) return;

    // Nếu đang có request PUT chạy, đợi lượt đó xong sẽ tự xử lý tiếp
    if (isSavingPolicyRef.current) return;

    const patch = pendingPatchRef.current;
    if (!Object.keys(patch).length) return;
    pendingPatchRef.current = {};

    isSavingPolicyRef.current = true;
    try {
      const { data: updated } = await api.put(`/policy/${activeChildId}`, patch);
      setRaw((prev) => ({
        ...prev,
        policy: Object.keys(pendingPatchRef.current).length ? prev.policy : updated,
      }));
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Không thể lưu chính sách.'), 'error');
      await loadAll();
    } finally {
      isSavingPolicyRef.current = false;
      // Nếu trong lúc đang lưu mà người dùng bấm tiếp, gộp lại và gửi 1 lần duy nhất
      if (Object.keys(pendingPatchRef.current).length) {
        clearTimeout(patchTimerRef.current);
        patchTimerRef.current = setTimeout(() => flushPolicyPatch(activeChildId), 250);
      }
    }
  };

  const updatePolicy = (patch, { debounce = false } = {}) => {
    if (!childId) {
      showToast('Vui lòng đăng nhập để thay đổi chính sách.', 'error');
      return;
    }
    const { web_categories, ...rest } = patch;
    setRaw((prev) => ({
      ...prev,
      policy: prev.policy
        ? {
          ...prev.policy,
          ...rest,
          ...(web_categories ? { active_categories: web_categories } : {}),
        }
        : prev.policy,
    }));
    pendingPatchRef.current = { ...pendingPatchRef.current, ...patch };
    clearTimeout(patchTimerRef.current);
    const currentChildId = childId;
    // Luôn có độ trễ tối thiểu 300ms để gom nhóm khi người dùng spam click
    patchTimerRef.current = setTimeout(
      () => flushPolicyPatch(currentChildId),
      debounce ? 700 : 300
    );
  };

  // 1-2. Duyệt / Từ chối yêu cầu của con (POST /requests/{id}/review)
  const reviewRequest = async (reqId, status, replyMessage) => {
    if (!reqId || reviewingReqIdsRef.current.has(reqId)) return;
    reviewingReqIdsRef.current.add(reqId);

    const targetReq =
      data.requestsHistory.find((r) => r.id === reqId) || data.child?.pendingRequest;

    const isTimeExtension = targetReq?.type === 'TIME_EXTENSION';
    const extraMinutes =
      status === 'APPROVED' && isTimeExtension
        ? Math.min(240, Math.max(1, parseInt(targetReq?.value, 10) || 15))
        : 0;

    try {
      await api.post(`/requests/${reqId}/review`, {
        status,
        parent_response_note: replyMessage,
        extra_minutes: extraMinutes,
      });
      if (status === 'APPROVED' && targetReq?.type === 'UNBLOCK_WEB' && targetReq?.value) {
        updateOverlay((o) => {
          o.domains[targetReq.value.toLowerCase()] = replyMessage;
        });
      }
      showToast(
        status === 'APPROVED' ? 'Đã duyệt yêu cầu của con.' : 'Đã từ chối yêu cầu.',
        'success'
      );
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    } finally {
      reviewingReqIdsRef.current.delete(reqId);
    }
  };

  const handleApproveRequest = (reqId, customReply = '') =>
    reviewRequest(reqId, 'APPROVED', customReply.trim() || 'Bố/Mẹ đồng ý yêu cầu của con.');

  const handleRejectRequest = (reqId, customReply = '') =>
    reviewRequest(reqId, 'REJECTED', customReply.trim() || 'Hôm nay muộn rồi, mai con dùng tiếp nhé.');

  // 3. Sửa lại lý do phản hồi
  const handleUpdateRequestReply = (reqId, newReply = '') => {
    const cleanReply = newReply.trim();
    if (!cleanReply) return;
    updateOverlay((o) => {
      o.replies[reqId] = cleanReply;
    });
    showToast('Đã cập nhật lý do phản hồi.', 'success');
  };

  // 4. Giới hạn giải trí của hôm nay (ngày thường / cuối tuần)
  const handleUpdateEntertainmentLimit = (newMinutes) => {
    updatePolicy({ [todayLimitField()]: newMinutes }, { debounce: true });
  };

  // 5. Các trường chính sách khác (bao gồm cả lịch tuần F1 & quy tắc ứng dụng F2)
  const handleUpdatePolicyField = (field, value) => {
    const categories = raw.policy?.active_categories || {};
    switch (field) {
      case 'safeSearch':
        return updatePolicy({ safesearch_enabled: value });
      case 'curfewStart':
        return updatePolicy({ curfew_start: value }, { debounce: true });
      case 'curfewEnd':
        return updatePolicy({ curfew_end: value }, { debounce: true });
      case 'blockAdultGambling':
        return updatePolicy({ web_categories: { ...categories, inappropriate: value } });
      case 'blockSocialStudyHours':
        return updatePolicy({ web_categories: { ...categories, social: value } });
      case 'weeklyScheduleConfig':
        updateOverlay((o) => {
          o.weeklyScheduleConfig = value;
        });
        return updatePolicy(
          {
            daily_limit_weekday_min: value?.weekdayLimit,
            daily_limit_weekend_min: value?.weekendLimit,
          },
          { debounce: true }
        );
      case 'appRules':
        updateOverlay((o) => {
          o.appRules = value;
        });
        return undefined;
      case 'agePreset6To11':
        updateOverlay((o) => {
          o.agePreset6To11 = value;
        });
        return undefined;
      default:
        return undefined;
    }
  };

  // 6. Danh mục lọc web: Chặn -> true trên server; lý do hiển thị cho con lưu cục bộ
  const handleUpdateWebCategory = (catId, newStatus, newReason) => {
    updateOverlay((o) => {
      o.categories[catId] = {
        reason: (newReason || '').trim() || o.categories[catId]?.reason,
      };
    });
    const categories = raw.policy?.active_categories || {};
    const shouldBlock = newStatus === 'BLOCK';
    if (categories[catId] !== shouldBlock) {
      updatePolicy({ web_categories: { ...categories, [catId]: shouldBlock } });
    }
  };

  // 7. Thêm hoặc cập nhật tên miền Chặn / Cho phép (custom_blacklist / custom_whitelist)
  const handleAddCustomDomain = (rawDomain, customAction, customReason = '') => {
    const domain = (rawDomain || '').trim().toLowerCase();
    if (!domain) return null;
    if (!childId || !raw.policy) {
      return { type: 'error', text: 'Vui lòng đăng nhập để quản lý tên miền.' };
    }

    const whitelist = data.policies.whitelistProtected || ['chinhphu.vn', '111.vn', '.edu.vn'];
    const isProtected = whitelist.some((rule) =>
      rule.startsWith('.') ? domain.endsWith(rule) : domain === rule
    );

    if (isProtected && customAction === 'BLOCKED') {
      return {
        type: 'error',
        text: `Tên miền "${domain}" thuộc danh sách an toàn & giáo dục nên luôn được miễn trừ chặn vĩnh viễn!`,
      };
    }

    // Nếu chỉ sửa lý do cho một tên miền đang ở chế độ SAFESEARCH thì giữ nguyên SAFESEARCH
    if (customAction === 'SAFESEARCH') {
      const safeReason = customReason.trim() || 'Ép IP VIP tìm kiếm an toàn';
      updateOverlay((o) => {
        o.domains[domain] = safeReason;
      });
      return {
        type: 'success',
        text: `Đã cập nhật lý do cho "${domain}": "${safeReason}".`,
      };
    }

    const finalAction = isProtected ? 'ALLOWED' : customAction;
    const finalReason = isProtected
      ? 'Danh sách miễn trừ cố định'
      : customReason.trim() ||
      (finalAction === 'BLOCKED'
        ? 'Phụ huynh chặn để đảm bảo an toàn và tập trung học tập'
        : 'Phụ huynh cho phép truy cập phục vụ học tập');

    updateOverlay((o) => {
      o.domains[domain] = finalReason;
    });

    const blacklist = (raw.policy.custom_blacklist || []).filter(
      (d) => d.toLowerCase() !== domain
    );
    const allowlist = (raw.policy.custom_whitelist || []).filter(
      (d) => d.toLowerCase() !== domain
    );
    if (finalAction === 'BLOCKED') blacklist.push(domain);
    else allowlist.push(domain);
    updatePolicy({ custom_blacklist: blacklist, custom_whitelist: allowlist });

    return {
      type: 'success',
      text: `Đã ${finalAction === 'BLOCKED' ? 'chặn' : 'cho phép'
        } "${domain}" với lý do: "${finalReason}".`,
    };
  };

  // 8. Sửa lý do hoặc trạng thái trực tiếp trên từng dòng DNS
  const handleUpdateDnsRule = (domain, newAction, newReason) =>
    handleAddCustomDomain(domain, newAction, newReason);

  // 9. Lệnh khẩn: Khóa máy / Mở khóa (POST /commands/{child_id}/urgent)
  const handleToggleDeviceLock = async () => {
    if (!childId) {
      showToast('Vui lòng đăng nhập để thực hiện thao tác này.', 'error');
      return;
    }
    if (isTogglingLockRef.current) return;
    isTogglingLockRef.current = true;

    const nextLocked = !isLocked;
    const command = nextLocked ? 'LOCK_NOW' : 'UNLOCK';
    try {
      await api.post(`/commands/${childId}/urgent`, {
        type: command,
        payload: {
          reason: command === 'LOCK_NOW' ? 'Bố/Mẹ đã khóa máy' : 'Bố/Mẹ đã mở khóa máy',
        },
      });
      setIsLocked(nextLocked);
      showToast(
        command === 'LOCK_NOW' ? 'Đã gửi lệnh khóa máy.' : 'Đã gửi lệnh mở khóa.',
        'success'
      );
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    } finally {
      isTogglingLockRef.current = false;
    }
  };

  // 10. Tạo mã kết nối 8 ký tự (POST /enroll/generate-code)
  const handleGenerateOtp = async () => {
    if (!childId || isGeneratingOtpRef.current) return;
    isGeneratingOtpRef.current = true;
    try {
      const { data: res } = await api.post('/enroll/generate-code', {
        child_id: childId,
        consent_confirmed: true,
      });
      setPairing({
        otpCode: res.code,
        expiresInSeconds: res.expires_in_seconds,
        generatedAt: Date.now(),
      });
      showToast('Đã tạo mã kết nối mới.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Không thể tạo mã kết nối.'), 'error');
    } finally {
      isGeneratingOtpRef.current = false;
    }
  };

  const toastStyles = {
    success: 'bg-emerald-50 text-emerald-900 border-emerald-300',
    error: 'bg-rose-50 text-rose-900 border-rose-300',
    info: 'bg-blue-50 text-blue-900 border-blue-300',
  };

  return (
    <>
      {toast && (
        <div
          role="status"
          className={`fixed bottom-4 right-4 z-[100] max-w-sm px-4 py-3 rounded-xl border shadow-lg text-xs font-semibold flex items-start gap-3 transition-all ${toastStyles[toast.type] || toastStyles.info
            }`}
        >
          <span className="flex-1">{toast.text}</span>
          <button
            type="button"
            onClick={dismissToast}
            className="opacity-60 hover:opacity-100 cursor-pointer"
          >
            ✕
          </button>
        </div>
      )}

      <ParentPortal
        data={data}
        isAuthenticated={Boolean(accessToken)}
        onNotify={showToast}
        onLogin={handleLogin}
        onRegister={handleRegister}
        onLogout={handleLogout}
        onApproveRequest={handleApproveRequest}
        onRejectRequest={handleRejectRequest}
        onUpdateRequestReply={handleUpdateRequestReply}
        onUpdateEntertainmentLimit={handleUpdateEntertainmentLimit}
        onUpdatePolicyField={handleUpdatePolicyField}
        onUpdateWebCategory={handleUpdateWebCategory}
        onAddCustomDomain={handleAddCustomDomain}
        onUpdateDnsRule={handleUpdateDnsRule}
        onToggleDeviceLock={handleToggleDeviceLock}
        onGenerateOtp={handleGenerateOtp}
      />
    </>
  );
}
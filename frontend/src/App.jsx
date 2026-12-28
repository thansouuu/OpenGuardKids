// File: src/App.jsx
import { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { getErrorMessage, setCsrfToken } from './services/api';
import ogkApi from './services/ogkApi';
import {
  buildDashboardData,
  emptyData,
  loadOverlay,
  saveOverlay,
  toApiAppRule,
  todayLimitField,
  CATEGORY_META,
} from './services/ogkAdapter';
import { scheduleToMatrix } from './components/schedule/scheduleUtils';
import ParentPortal from './layout/ParentPortal';

const POLL_INTERVAL_MS = 10000;
// Chỉ là dấu hiệu "có thể còn phiên", không chứa bí mật: giúp người chưa đăng nhập không gọi /auth/me rồi nhận 401
const SESSION_HINT_KEY = 'ogk_has_session';
const TOAST_COOLDOWN_MS = 800;

// Lý do mặc định do giao diện tự điền, không coi là lời phụ huynh viết
const DEFAULT_DOMAIN_REASONS = [
  'Phụ huynh chặn để đảm bảo an toàn',
  'Phụ huynh chặn để đảm bảo an toàn và tập trung học tập',
  'Phụ huynh cho phép phục vụ học tập',
  'Phụ huynh cho phép truy cập phục vụ học tập',
  'Bị bộ lọc danh mục chặn',
];

export default function App() {
  // FE-04: phiên nằm trong Cookie HttpOnly nên JavaScript không biết token; hỏi /auth/me để biết còn đăng nhập không
  const [authStatus, setAuthStatus] = useState(() =>
    localStorage.getItem(SESSION_HINT_KEY) ? 'checking' : 'anonymous'
  ); // 'checking' | 'authenticated' | 'anonymous'
  const [raw, setRaw] = useState({
    profile: null,
    policy: null,
    daySummary: null,
    weekSummary: null,
    audit: null,
  });
  const [pairing, setPairing] = useState(null);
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
  const isAddingTimeRef = useRef(false);
  const isWipingRef = useRef(false);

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
    isAddingTimeRef.current = false;
    isWipingRef.current = false;
    localStorage.removeItem(SESSION_HINT_KEY);
    setCsrfToken(null);
    setAuthStatus('anonymous');
    setRaw({ profile: null, policy: null, daySummary: null, weekSummary: null, audit: null });
    setPairing(null);
  }, []);

  // Tải toàn bộ dữ liệu của Phụ huynh & hồ sơ con đầu tiên từ OGK-Server
  const loadAll = useCallback(async () => {
    if (!localStorage.getItem(SESSION_HINT_KEY)) return;
    try {
      const { data: profile } = await ogkApi.getProfile();
      setCsrfToken(profile.csrf_token);
      setAuthStatus('authenticated');
      const child = profile.children?.[0];
      if (!child) {
        setRaw({ profile, policy: null, daySummary: null, weekSummary: null, audit: null });
        return;
      }
      const [policy, daySummary, weekSummary, audit] = await Promise.all([
        ogkApi.getPolicy(child.id).then((r) => r.data),
        ogkApi.getReport(child.id, 'day').then((r) => r.data),
        ogkApi.getReport(child.id, 'week').then((r) => r.data),
        ogkApi.getAuditLog(child.id).then((r) => r.data),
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
        // Máy chủ tạm lỗi lúc vừa mở trang: hiện form đăng nhập thay vì màn hình chờ mãi
        setAuthStatus((status) => (status === 'checking' ? 'anonymous' : status));
        showToast(getErrorMessage(err), 'error');
      }
    }
  }, [clearSession, showToast]);

  useEffect(() => {
    if (authStatus === 'anonymous') return undefined;
    const firstLoad = setTimeout(loadAll, 0);
    const timer = authStatus === 'authenticated' ? setInterval(loadAll, POLL_INTERVAL_MS) : null;
    return () => {
      clearTimeout(firstLoad);
      clearInterval(timer);
    };
  }, [authStatus, loadAll]);

  useEffect(() => () => clearTimeout(patchTimerRef.current), []);

  const data = useMemo(
    () => (raw.profile ? buildDashboardData({ ...raw, pairing }) : emptyData),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [raw, pairing, overlayTick]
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
  const handleLogin = async (email, password, totpCode) => {
    try {
      const body = { email, password };
      if (totpCode) body.totp_code = totpCode; // chỉ gửi khi tài khoản bật xác thực 2 lớp
      const { data: res } = await ogkApi.login(body);
      // Không lưu res.access_token: trình duyệt đã nhận Cookie HttpOnly từ server
      setCsrfToken(res.csrf_token);
      localStorage.setItem(SESSION_HINT_KEY, '1');
      setAuthStatus('authenticated');
      showToast(`Xin chào ${res.user.full_name}!`, 'success');
      return { ok: true };
    } catch (err) {
      return { ok: false, message: getErrorMessage(err) };
    }
  };

  const handleRegister = async (fullName, email, password) => {
    try {
      await ogkApi.register({ full_name: fullName, email, password });
    } catch (err) {
      return { ok: false, message: getErrorMessage(err) };
    }
    return handleLogin(email, password);
  };

  const handleLogout = async () => {
    try {
      await ogkApi.logout();
    } catch {
      // Phiên có thể đã hết hạn, vẫn xóa trạng thái cục bộ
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
      const { data: updated } = await ogkApi.updatePolicy(activeChildId, patch);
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

    // extra_minutes chỉ có nghĩa khi DUYỆT yêu cầu xin thêm giờ. Từ chối hoặc duyệt yêu cầu mở web thì không gửi
    // (trước đây gửi 0 và máy chủ báo "Input should be greater than or equal to 1").
    const isTimeExtension = targetReq?.type === 'TIME_EXTENSION';
    const body = { status, parent_response_note: replyMessage };
    if (status === 'APPROVED' && isTimeExtension) {
      body.extra_minutes = Math.min(240, Math.max(1, parseInt(targetReq?.value, 10) || 15));
    }

    try {
      await ogkApi.reviewRequest(reqId, body);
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
    ogkApi
      .updateRequestNote(reqId, cleanReply)
      .then(() => {
        showToast('Đã cập nhật lời nhắn, máy của con sẽ nhận trong khoảng 1 phút.', 'success');
        return loadAll();
      })
      .catch((err) => showToast(getErrorMessage(err), 'error'));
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
      case 'curfewEnabled':
        return updatePolicy({ curfew_enabled: Boolean(value) });
      case 'curfewStart':
        return updatePolicy({ curfew_start: value }, { debounce: true });
      case 'curfewEnd':
        return updatePolicy({ curfew_end: value }, { debounce: true });
      case 'blockAdultGambling':
        return updatePolicy({ web_categories: { ...categories, inappropriate: value } });
      case 'blockSocialStudyHours':
        return updatePolicy({ web_categories: { ...categories, social: value } });
      case 'weeklyScheduleConfig':
        return updatePolicy(
          {
            weekday_limit_minutes: value.weekdayLimit,
            weekend_limit_minutes: value.weekendLimit,
            weekly_schedule: scheduleToMatrix(value.weeklySchedule),
          },
          { debounce: true }
        );
      case 'appRules':
        return updatePolicy({ app_rules: value.map(toApiAppRule) });
      case 'agePreset6To11':
        // Backend tự áp đúng bộ danh mục theo độ tuổi (FE-07), giao diện không tự ghép khóa danh mục
        return updatePolicy({ apply_age_preset: value });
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
    const patch = {};
    if (categories[catId] !== shouldBlock) patch.web_categories = { ...categories, [catId]: shouldBlock };
    const note = (newReason || '').trim();
    const savedNote = raw.policy?.block_reasons?.categories?.[catId] || '';
    if (note && note !== savedNote && note !== CATEGORY_META[catId]?.reason) {
      patch.block_reasons = { categories: { [catId]: note } };
    }
    if (Object.keys(patch).length) updatePolicy(patch);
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
    // Chỉ gửi lời phụ huynh tự viết; chuỗi rỗng = xóa lời cũ (vd. đổi từ chặn sang cho phép)
    const typed = customReason.trim();
    const note = finalAction === 'BLOCKED' && !DEFAULT_DOMAIN_REASONS.includes(typed) ? typed : '';
    updatePolicy({
      custom_blacklist: blacklist,
      custom_whitelist: allowlist,
      block_reasons: { domains: { [domain]: note } },
    });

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
  // Hai nút riêng: web không biết chắc máy đang khóa hay không (tải lại trang, khóa từ máy khác)
  const handleSetDeviceLock = async (locked) => {
    if (!childId) {
      showToast('Vui lòng đăng nhập để thực hiện thao tác này.', 'error');
      return;
    }
    if (isTogglingLockRef.current) return;
    isTogglingLockRef.current = true;

    const command = locked ? 'LOCK_NOW' : 'UNLOCK';
    try {
      await ogkApi.sendUrgentCommand(childId, {
        type: command,
        payload: {
          reason: command === 'LOCK_NOW' ? 'Bố/Mẹ đã khóa máy' : 'Bố/Mẹ đã mở khóa máy',
        },
      });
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

  // Lệnh khẩn: Cộng thêm giờ ngay (F4)
  const handleAddTime = async (minutes = 15) => {
    if (!childId || isAddingTimeRef.current) return;
    isAddingTimeRef.current = true;
    try {
      await ogkApi.sendUrgentCommand(childId, {
        type: 'ADD_TIME',
        payload: { minutes, reason: `Bố/Mẹ cộng thêm ${minutes} phút` },
      });
      showToast(`Đã gửi lệnh cộng thêm ${minutes} phút.`, 'success');
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    } finally {
      isAddingTimeRef.current = false;
    }
  };

  // Xóa toàn bộ dữ liệu hoạt động của con trên máy chủ (F3)
  const handleWipeChildData = async () => {
    if (!childId || isWipingRef.current) return;
    isWipingRef.current = true;
    try {
      const { data: res } = await ogkApi.wipeChildData(childId);
      showToast(
        `Đã xóa ${res.deleted_events_count} sự kiện và ${res.deleted_requests_count} yêu cầu của con.`,
        'success'
      );
      await loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Không thể xóa dữ liệu.'), 'error');
    } finally {
      isWipingRef.current = false;
    }
  };

  // 10. Tạo mã kết nối 8 ký tự (POST /enroll/generate-code); phụ huynh phải tự tích đồng ý
  const handleGenerateOtp = async (consentConfirmed) => {
    if (!childId || isGeneratingOtpRef.current) return;
    if (consentConfirmed !== true) {
      showToast('Vui lòng tích ô xác nhận đồng ý trước khi tạo mã.', 'error');
      return;
    }
    isGeneratingOtpRef.current = true;
    try {
      const { data: res } = await ogkApi.generatePairingCode({
        child_id: childId,
        consent_confirmed: consentConfirmed,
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
    success: 'bg-slate-950 text-white',
    error: 'bg-slate-950 text-white',
    info: 'bg-slate-950 text-white',
  };

  return (
    <>
      {toast && (
        <div
          role="status"
          className={`toast-in fixed bottom-20 md:bottom-6 inset-x-0 mx-auto z-[100] w-max max-w-[calc(100vw-2rem)] px-4 py-2.5 rounded-lg shadow-lg text-sm flex items-center gap-3 ${toastStyles[toast.type] || toastStyles.info
            }`}
        >
          <span className="flex-1">{toast.text}</span>
          <button
            type="button"
            onClick={dismissToast}
            className="opacity-60 hover:opacity-100 cursor-pointer"
            aria-label="Đóng thông báo"
            title="Đóng thông báo"
          >
            ✕
          </button>
        </div>
      )}

      {authStatus === 'checking' ? (
        <div className="min-h-dvh flex items-center justify-center text-sm text-slate-500">
          Đang kiểm tra phiên đăng nhập...
        </div>
      ) : (
      <ParentPortal
        data={data}
        isAuthenticated={authStatus === 'authenticated'}
        onNotify={showToast}
        onLogin={handleLogin}
        onRegister={handleRegister}
        onLogout={handleLogout}
        onProfileChanged={loadAll}
        childId={childId}
        rawPolicy={raw.policy}
        rawWeekSummary={raw.weekSummary}
        onPatchPolicy={updatePolicy}
        onApproveRequest={handleApproveRequest}
        onRejectRequest={handleRejectRequest}
        onUpdateRequestReply={handleUpdateRequestReply}
        onUpdateEntertainmentLimit={handleUpdateEntertainmentLimit}
        onUpdatePolicyField={handleUpdatePolicyField}
        onUpdateWebCategory={handleUpdateWebCategory}
        onAddCustomDomain={handleAddCustomDomain}
        onUpdateDnsRule={handleUpdateDnsRule}
        onSetDeviceLock={handleSetDeviceLock}
        onAddTime={handleAddTime}
        onWipeChildData={handleWipeChildData}
        onGenerateOtp={handleGenerateOtp}
      />
      )}
    </>
  );
}
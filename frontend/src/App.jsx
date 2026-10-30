// File: src/App.jsx
import { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import api, { getErrorMessage } from './services/api';
import {
  buildDashboardData,
  emptyData,
  loadOverlay,
  saveOverlay,
  todayLimitField,
  toApiRequestType,
} from './services/ogkAdapter';
import ParentPortal from './ParentPortal';
import ChildAgent from './ChildAgent';

const AGENT_STORAGE_KEY = 'ogk_agent_device';
const POLL_INTERVAL_MS = 10000;
const HEARTBEAT_INTERVAL_MS = 30000;

const loadAgentDevice = () => {
  try {
    return JSON.parse(localStorage.getItem(AGENT_STORAGE_KEY) || 'null');
  } catch {
    return null;
  }
};

export default function App() {
  const [viewMode, setViewMode] = useState('PARENT'); // 'PARENT' | 'AGENT'
  const [accessToken, setAccessToken] = useState(() => localStorage.getItem('access_token') || '');
  const [raw, setRaw] = useState({ profile: null, policy: null, daySummary: null, weekSummary: null, audit: null });
  const [pairing, setPairing] = useState(null);
  const [isLocked, setIsLocked] = useState(false);
  const [overlayTick, setOverlayTick] = useState(0);
  const [toast, setToast] = useState(null);

  // State của máy con giả lập (OGK-Agent chạy trong trình duyệt)
  const [agentDevice, setAgentDevice] = useState(loadAgentDevice);
  const [agentWsConnected, setAgentWsConnected] = useState(false);
  const [agentLocked, setAgentLocked] = useState(false);
  const [agentNotice, setAgentNotice] = useState(null);

  const pendingPatchRef = useRef({});
  const patchTimerRef = useRef(null);
  const agentDeviceRef = useRef(agentDevice);

  const showToast = useCallback((text, type = 'info') => {
    setToast({ text, type, id: Date.now() });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(t);
  }, [toast]);

  const childId = raw.profile?.children?.[0]?.id ?? null;

  const clearSession = useCallback(() => {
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
        api.get(`/audit/${child.id}`, { params: { page: 1, limit: 30 } }).then((r) => r.data),
      ]);
      setRaw((prev) => ({
        profile,
        // Giữ bản nháp chính sách đang chờ lưu (debounce) để thanh trượt không bị nhảy ngược
        policy: Object.keys(pendingPatchRef.current).length ? prev.policy : policy,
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
    // Tải ngay lần đầu rồi làm mới định kỳ để thấy yêu cầu mới của con & trạng thái máy
    const firstLoad = setTimeout(loadAll, 0);
    const timer = setInterval(loadAll, POLL_INTERVAL_MS);
    return () => {
      clearTimeout(firstLoad);
      clearInterval(timer);
    };
  }, [accessToken, loadAll]);

  const data = useMemo(
    () => (raw.profile ? buildDashboardData({ ...raw, pairing, isLocked }) : emptyData),
    // overlayTick: lý do Chặn/Cho phép lưu cục bộ vừa thay đổi
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [raw, pairing, isLocked, overlayTick]
  );

  const updateOverlay = (mutator) => {
    if (!childId) return;
    const overlay = loadOverlay(childId);
    mutator(overlay);
    saveOverlay(childId, overlay);
    setOverlayTick((n) => n + 1);
  };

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
  };

  // ===== POLICY (PUT /policy/{child_id}) =====
  const flushPolicyPatch = async () => {
    const patch = pendingPatchRef.current;
    pendingPatchRef.current = {};
    if (!childId || !Object.keys(patch).length) return;
    try {
      const { data: updated } = await api.put(`/policy/${childId}`, patch);
      setRaw((prev) => ({ ...prev, policy: updated }));
      loadAll();
    } catch (err) {
      showToast(getErrorMessage(err, 'Không thể lưu chính sách.'), 'error');
      loadAll();
    }
  };

  const updatePolicy = (patch, { debounce = false } = {}) => {
    if (!childId) return;
    // Cập nhật ngay trên giao diện; `web_categories` của request tương ứng `active_categories` của response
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
    patchTimerRef.current = setTimeout(flushPolicyPatch, debounce ? 700 : 0);
  };

  // 1-2. Duyệt / Từ chối yêu cầu của con (POST /requests/{id}/review)
  const reviewRequest = async (reqId, status, replyMessage) => {
    const targetReq = data.requestsHistory.find((r) => r.id === reqId);
    const extraMinutes = Math.min(240, Math.max(1, parseInt(targetReq?.value, 10) || 15));
    try {
      await api.post(`/requests/${reqId}/review`, {
        status,
        parent_response_note: replyMessage,
        extra_minutes: extraMinutes,
      });
      if (status === 'APPROVED' && targetReq?.type === 'UNBLOCK_WEB') {
        updateOverlay((o) => {
          o.domains[targetReq.value.toLowerCase()] = replyMessage;
        });
      }
      showToast(status === 'APPROVED' ? 'Đã duyệt yêu cầu của con.' : 'Đã từ chối yêu cầu.', 'success');
      loadAll();
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    }
  };

  const handleApproveRequest = (reqId, customReply = '') =>
    reviewRequest(reqId, 'APPROVED', customReply.trim() || 'Bố/Mẹ đồng ý yêu cầu của con.');

  const handleRejectRequest = (reqId, customReply = '') =>
    reviewRequest(reqId, 'REJECTED', customReply.trim() || 'Hôm nay muộn rồi, mai con dùng tiếp nhé.');

  // 3. Sửa lại lý do phản hồi (backend chưa có API sửa riêng lời nhắn -> lưu cục bộ)
  const handleUpdateRequestReply = (reqId, newReply = '') => {
    const cleanReply = newReply.trim();
    if (!cleanReply) return;
    updateOverlay((o) => {
      o.replies[reqId] = cleanReply;
    });
  };

  // 4. Con gửi yêu cầu mới từ máy con (POST /requests)
  const handleSendChildRequest = async ({ type, value, reason }) => {
    if (!agentDevice) {
      showToast('Máy của con chưa được ghép đôi. Hãy nhập mã kết nối trước.', 'error');
      return;
    }
    try {
      await api.post('/requests', {
        device_id: agentDevice.deviceId,
        child_id: agentDevice.childId,
        request_type: toApiRequestType(type),
        subject: value,
        reason,
      });
      showToast('Đã gửi yêu cầu tới Bố/Mẹ.', 'success');
      loadAll();
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    }
  };

  // 5. Giới hạn giải trí của hôm nay (ngày thường / cuối tuần)
  const handleUpdateEntertainmentLimit = (newMinutes) => {
    updatePolicy({ [todayLimitField()]: newMinutes }, { debounce: true });
  };

  // 6. Các trường chính sách khác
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
      default:
        return undefined;
    }
  };

  // 7. Danh mục lọc web: Chặn -> true trên server; lý do hiển thị cho con lưu cục bộ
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

  // 8. Thêm hoặc cập nhật tên miền Chặn / Cho phép (custom_blacklist / custom_whitelist)
  const handleAddCustomDomain = (rawDomain, customAction, customReason = '') => {
    const domain = (rawDomain || '').trim().toLowerCase();
    if (!domain) return null;
    if (!childId || !raw.policy) {
      return { type: 'error', text: 'Vui lòng đăng nhập để quản lý tên miền.' };
    }

    const whitelist = data.policies.whitelistProtected;
    const isProtected = whitelist.some((rule) =>
      rule.startsWith('.') ? domain.endsWith(rule) : domain === rule
    );

    if (isProtected && customAction === 'BLOCKED') {
      return {
        type: 'error',
        text: `Tên miền "${domain}" thuộc danh sách an toàn & giáo dục nên luôn được miễn trừ chặn vĩnh viễn!`,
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

    const blacklist = (raw.policy.custom_blacklist || []).filter((d) => d.toLowerCase() !== domain);
    const allowlist = (raw.policy.custom_whitelist || []).filter((d) => d.toLowerCase() !== domain);
    if (finalAction === 'BLOCKED') blacklist.push(domain);
    else allowlist.push(domain);
    updatePolicy({ custom_blacklist: blacklist, custom_whitelist: allowlist });

    return {
      type: 'success',
      text: `Đã ${finalAction === 'BLOCKED' ? 'chặn' : 'cho phép'} "${domain}" với lý do: "${finalReason}".`,
    };
  };

  // 9. Sửa lý do hoặc trạng thái trực tiếp trên từng dòng DNS
  const handleUpdateDnsRule = (domain, newAction, newReason) =>
    handleAddCustomDomain(domain, newAction, newReason);

  // 10. Lệnh khẩn: Khóa máy / Mở khóa (POST /commands/{child_id}/urgent -> WebSocket < 5s)
  const handleToggleDeviceLock = async () => {
    if (!childId) return;
    const command = isLocked ? 'UNLOCK' : 'LOCK_NOW';
    try {
      await api.post(`/commands/${childId}/urgent`, {
        type: command,
        payload: { reason: command === 'LOCK_NOW' ? 'Bố/Mẹ đã khóa máy' : 'Bố/Mẹ đã mở khóa máy' },
      });
      setIsLocked(!isLocked);
      showToast(command === 'LOCK_NOW' ? 'Đã gửi lệnh khóa máy.' : 'Đã gửi lệnh mở khóa.', 'success');
      loadAll();
    } catch (err) {
      showToast(getErrorMessage(err), 'error');
    }
  };

  // 11. Tạo mã kết nối 8 ký tự (POST /enroll/generate-code)
  const handleGenerateOtp = async () => {
    if (!childId) return;
    try {
      const { data: res } = await api.post('/enroll/generate-code', {
        child_id: childId,
        consent_confirmed: true,
      });
      setPairing({ otpCode: res.code, expiresInSeconds: res.expires_in_seconds });
    } catch (err) {
      showToast(getErrorMessage(err, 'Không thể tạo mã kết nối.'), 'error');
    }
  };

  // ===== MÁY CON GIẢ LẬP (OGK-Agent) =====
  const saveAgentDevice = (dev) => {
    agentDeviceRef.current = dev;
    setAgentDevice(dev);
    if (dev) localStorage.setItem(AGENT_STORAGE_KEY, JSON.stringify(dev));
    else localStorage.removeItem(AGENT_STORAGE_KEY);
  };

  const sendHeartbeat = useCallback(async () => {
    const dev = agentDeviceRef.current;
    if (!dev) return;
    try {
      const { data: hb } = await api.post('/heartbeat', {
        device_id: dev.deviceId,
        policy_version: dev.policyVersion || 1,
        entertainment_used_sec: dev.entertainmentSec || 0,
        study_used_sec: dev.studySec || 0,
      });
      if (hb.latest_policy_version !== dev.policyVersion) {
        saveAgentDevice({ ...agentDeviceRef.current, policyVersion: hb.latest_policy_version });
      }
    } catch (err) {
      const code = err?.response?.status;
      if (code === 404 || code === 403) {
        saveAgentDevice(null);
        setAgentNotice({ type: 'error', text: 'Máy đã bị thu hồi hoặc không còn trên máy chủ. Hãy ghép đôi lại.' });
      }
    }
  }, []);

  const handlePairAgent = async (code, deviceName) => {
    try {
      const { data: res } = await api.post('/enroll/pair', {
        code: code.trim().toUpperCase(),
        device_name: deviceName.trim() || 'PC-PhongHoc',
        device_fingerprint: `browser-${Date.now()}`,
      });
      saveAgentDevice({
        deviceId: res.device_id,
        childId: res.child_id,
        deviceName: deviceName.trim() || 'PC-PhongHoc',
        policyVersion: res.policy?.version || 1,
        entertainmentSec: 0,
        studySec: 0,
      });
      setAgentNotice({ type: 'success', text: 'Đã ghép đôi máy với Bố/Mẹ thành công.' });
      setPairing(null);
      setTimeout(() => {
        sendHeartbeat();
        loadAll();
      }, 300);
      return { ok: true };
    } catch (err) {
      return { ok: false, message: getErrorMessage(err, 'Mã kết nối không hợp lệ.') };
    }
  };

  const handleUnpairAgent = () => {
    saveAgentDevice(null);
    setAgentLocked(false);
    setAgentNotice(null);
  };

  // Gửi hoạt động mẫu như Agent thật: heartbeat (số giây đã dùng) + lô sự kiện F3
  const handleSimulateActivity = async () => {
    const dev = agentDeviceRef.current;
    if (!dev) return;
    const updated = {
      ...dev,
      entertainmentSec: (dev.entertainmentSec || 0) + 15 * 60,
      studySec: (dev.studySec || 0) + 30 * 60,
    };
    saveAgentDevice(updated);
    const nowTs = Math.floor(Date.now() / 1000);
    const rand = Math.random().toString(36).slice(2, 10);
    const policyId = raw.policy?.policy_id || `pol_child${dev.childId}_v${dev.policyVersion || 1}`;
    const blocked = raw.policy?.custom_blacklist?.[0] || 'bet88.com';
    const event = (suffix, type, subject, duration, offset) => ({
      idempotency_key: `sim-${rand}-${suffix}`,
      ts: nowTs - offset,
      device_id: dev.deviceId,
      child_id: dev.childId,
      type,
      subject,
      duration_sec: duration,
      policy_id: policyId,
    });
    try {
      await sendHeartbeat();
      await api.post('/events/batch', [
        event('study', 'app_stop', 'code.exe', 30 * 60, 120),
        event('game', 'app_stop', 'valorant.exe', 15 * 60, 60),
        event('web', 'domain_query', 'hcmus.edu.vn', 0, 30),
        event('block', 'blocked_domain', blocked, 0, 10),
      ]);
      setAgentNotice({ type: 'info', text: 'Đã gửi hoạt động mẫu (+30 phút học, +15 phút giải trí) lên máy chủ.' });
      loadAll();
    } catch (err) {
      setAgentNotice({ type: 'error', text: getErrorMessage(err) });
    }
  };

  // Kênh WebSocket nhận lệnh khẩn từ Bố/Mẹ (< 5 giây)
  useEffect(() => {
    if (!agentDevice?.deviceId) return undefined;
    let ws;
    let retryTimer;
    let closedByEffect = false;

    const handleCommand = (msg) => {
      const p = msg.payload || {};
      switch (msg.type) {
        case 'LOCK_NOW':
          setAgentLocked(true);
          setAgentNotice({ type: 'error', text: `🔒 ${p.reason || 'Bố/Mẹ đã khóa máy'}` });
          break;
        case 'UNLOCK':
          setAgentLocked(false);
          setAgentNotice({ type: 'success', text: `🟢 ${p.reason || 'Bố/Mẹ đã mở khóa máy'}` });
          break;
        case 'ADD_TIME':
          setAgentLocked(false);
          setAgentNotice({
            type: 'success',
            text: `⏱️ Bố/Mẹ cộng thêm ${p.minutes || 15} phút${p.parent_note ? `: "${p.parent_note}"` : ''}`,
          });
          break;
        case 'REQUEST_REJECTED':
          setAgentNotice({ type: 'error', text: `Bố/Mẹ từ chối yêu cầu${p.parent_note ? `: "${p.parent_note}"` : ''}` });
          break;
        case 'SYNC_POLICY':
          setAgentNotice({
            type: 'info',
            text:
              p.reason === 'UNBLOCK_DOMAIN_APPROVED'
                ? `Bố/Mẹ đã mở trang "${p.domain}"${p.parent_note ? `: "${p.parent_note}"` : ''}`
                : 'Đã cập nhật chính sách mới từ Bố/Mẹ.',
          });
          break;
        case 'WIPE_LOCAL_CACHE':
          setAgentNotice({ type: 'info', text: 'Bố/Mẹ đã xóa dữ liệu hoạt động. Bộ đệm trên máy đã được làm sạch.' });
          break;
        default:
          return;
      }
      loadAll();
    };

    const connect = () => {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      ws = new WebSocket(`${proto}//${window.location.host}/ws/device/${agentDevice.deviceId}`);
      ws.onopen = () => setAgentWsConnected(true);
      ws.onclose = () => {
        setAgentWsConnected(false);
        if (!closedByEffect) retryTimer = setTimeout(connect, 3000);
      };
      ws.onmessage = (ev) => {
        try {
          handleCommand(JSON.parse(ev.data));
        } catch {
          // Bỏ qua gói tin không phải JSON
        }
      };
    };

    connect();
    sendHeartbeat();
    const hbTimer = setInterval(sendHeartbeat, HEARTBEAT_INTERVAL_MS);
    return () => {
      closedByEffect = true;
      clearTimeout(retryTimer);
      clearInterval(hbTimer);
      if (ws) ws.close();
    };
  }, [agentDevice?.deviceId, loadAll, sendHeartbeat]);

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
          className={`fixed bottom-4 right-4 z-[100] max-w-sm px-4 py-3 rounded-xl border shadow-lg text-xs font-semibold flex items-start gap-3 ${
            toastStyles[toast.type] || toastStyles.info
          }`}
        >
          <span className="flex-1">{toast.text}</span>
          <button onClick={() => setToast(null)} className="opacity-60 hover:opacity-100 cursor-pointer">
            ✕
          </button>
        </div>
      )}

      {viewMode === 'PARENT' ? (
        <ParentPortal
          data={data}
          isAuthenticated={Boolean(accessToken)}
          onLogin={handleLogin}
          onRegister={handleRegister}
          onLogout={handleLogout}
          onSwitchToAgent={() => setViewMode('AGENT')}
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
      ) : (
        <ChildAgent
          data={data}
          agent={{
            device: agentDevice,
            wsConnected: agentWsConnected,
            locked: agentLocked,
            notice: agentNotice,
          }}
          onPairAgent={handlePairAgent}
          onUnpairAgent={handleUnpairAgent}
          onSimulateActivity={handleSimulateActivity}
          onDismissNotice={() => setAgentNotice(null)}
          onSwitchToParent={() => setViewMode('PARENT')}
          onSendChildRequest={handleSendChildRequest}
        />
      )}
    </>
  );
}

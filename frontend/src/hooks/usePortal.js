// File: src/hooks/usePortal.js
// Trạng thái và thao tác dùng chung của web phụ huynh (tách từ ParentPortal.jsx, không đổi hành vi).
import { useState, useEffect, useRef, useCallback } from 'react';
import { LayoutDashboard, BarChart3, Sliders, Link2, LogIn, History, MessageSquare, ClipboardList, ShieldCheck } from 'lucide-react';

// Làm sạch tiền tố tự động để không bị lồng chuỗi khi spam click Đổi trạng thái tên miền
const stripAutoReasonWrapper = (reason = '') => {
  let cleaned = reason.trim();
  const wrapperRegex = /^Phụ huynh đã (?:cho phép truy cập|chặn)\s*\((.*)\)$/i;
  while (wrapperRegex.test(cleaned)) {
    cleaned = cleaned.replace(wrapperRegex, '$1').trim();
  }
  return cleaned;
};

export function usePortal(props) {
  const {
    data, isAuthenticated, onNotify, onLogin, onRegister, onLogout, onApproveRequest, onRejectRequest, onUpdateRequestReply, onUpdatePolicyField, onUpdateWebCategory, onAddCustomDomain, onUpdateDnsRule,
  } = props;

  const [selectedRoute, setActiveRoute] = useState('/dashboard');
  // Chưa đăng nhập thì luôn ở '/login'; khi đã đăng nhập thì bỏ hoàn toàn trang '/login'
  const activeRoute = !isAuthenticated
    ? '/login'
    : selectedRoute === '/login'
    ? '/dashboard'
    : selectedRoute;

  // Menu ngăn kéo trên điện thoại
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // State Đăng nhập
  const [authMode, setAuthMode] = useState('login'); // 'login' | 'register' | 'forgot' (liên kết ?reset=... do AuthPage xử lý)
  const [nameInput, setNameInput] = useState('');
  const [emailInput, setEmailInput] = useState(data?.parent?.email || '');
  const [passwordInput, setPasswordInput] = useState('');
  const [totpInput, setTotpInput] = useState('');
  const [authError, setAuthError] = useState('');
  const [authLoading, setAuthLoading] = useState(false);

  // State nhập tên miền tùy chỉnh & Lý do Chặn / Cho phép (/policies)
  const [customDomain, setCustomDomain] = useState('');
  const [customAction, setCustomAction] = useState('BLOCKED');
  const [customReason, setCustomReason] = useState('');
  const [policyMessage, setPolicyMessage] = useState(null);

  // Refs quản lý thông báo & chống spam click nội bộ
  const policyMsgTimerRef = useRef(null);
  const lastActionRef = useRef({ key: '', time: 0 });

  const showPolicyBanner = useCallback((msgObj) => {
    if (!msgObj) return;
    clearTimeout(policyMsgTimerRef.current);
    setPolicyMessage(msgObj);
    policyMsgTimerRef.current = setTimeout(() => {
      setPolicyMessage(null);
    }, 3500);
  }, []);

  useEffect(() => {
    return () => clearTimeout(policyMsgTimerRef.current);
  }, []);

  const isSpamClick = useCallback((actionKey, cooldownMs = 500) => {
    const now = Date.now();
    if (
      lastActionRef.current.key === actionKey &&
      now - lastActionRef.current.time < cooldownMs
    ) {
      return true;
    }
    lastActionRef.current = { key: actionKey, time: now };
    return false;
  }, []);

  // State sửa lý do cho từng Danh mục lọc web
  const [editingCatId, setEditingCatId] = useState(null);
  const [editingCatReason, setEditingCatReason] = useState('');

  // State sửa lý do trực tiếp cho từng Tên miền trong danh sách DNS
  const [editingDomainKey, setEditingDomainKey] = useState(null);
  const [editingDomainReason, setEditingDomainReason] = useState('');

  // State nhập lời nhắn / lý do khi Duyệt hoặc Từ chối yêu cầu của con (/dashboard & /requests)
  const [replyInputs, setReplyInputs] = useState({});
  const [editingReplyReqId, setEditingReplyReqId] = useState(null);
  const [editingReplyText, setEditingReplyText] = useState('');

  // Xác nhận 2 bước trước khi xóa dữ liệu của con (F3) & checkbox đồng ý khi tạo mã ghép đôi (Nghị định 13/2023)
  const [wipeConfirming, setWipeConfirming] = useState(false);
  const [consentChecked, setConsentChecked] = useState(false);

  // State đếm ngược OTP (/devices/pair)
  const [countdown, setCountdown] = useState(data?.pairing?.expiresInSeconds ?? 600);

  // Điều chỉnh state khi props thay đổi theo chuẩn React (tránh setState trong effect)
  const parentEmail = data?.parent?.email || '';
  const [prevParentEmail, setPrevParentEmail] = useState(parentEmail);
  if (parentEmail && parentEmail !== prevParentEmail) {
    setPrevParentEmail(parentEmail);
    setEmailInput(parentEmail);
  }

  const rawOtpCode = data?.pairing?.otpCode;
  const [prevOtpCode, setPrevOtpCode] = useState(rawOtpCode);
  if (rawOtpCode !== prevOtpCode) {
    setPrevOtpCode(rawOtpCode);
    setCountdown(data?.pairing?.expiresInSeconds ?? 600);
  }

  useEffect(() => {
    if (activeRoute !== '/devices/pair') return undefined;
    const timer = setInterval(() => {
      setCountdown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [activeRoute]);

  const formatCountdown = (sec) => {
    const m = Math.floor(sec / 60).toString().padStart(2, '0');
    const s = (sec % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
  };

  // Gợi ý lý do nhanh cho Phụ huynh khi Chặn hoặc Cho phép
  const quickReasons =
    customAction === 'BLOCKED'
      ? [
          'Nội dung không phù hợp lứa tuổi',
          'Chứa trò chơi / cờ bạc gây mất tập trung',
          'Tạm khóa trong khung giờ học bài',
          'Trang web chưa xác thực độ an toàn',
        ]
      : [
          'Trang phục vụ học tập & tra cứu bài giảng',
          'Cổng thông tin trường học / khóa học trực tuyến',
          'Bố/Mẹ cho phép giải trí cuối tuần',
          'Tài liệu tham khảo môn Tin học & Ngoại ngữ',
        ];

  // Tính toán các chỉ số hiển thị từ data
  const screenTime = data?.child?.screenTime || {
    entertainmentUsedMinutes: 0,
    entertainmentLimitMinutes: 60,
    studyUsedMinutes: 0,
    systemUsedMinutes: 0,
  };

  const systemMinutes =
    screenTime.systemUsedMinutes ??
    (data?.appUsageTop || [])
      .filter((a) => a.category === 'SYSTEM')
      .reduce((sum, a) => sum + a.minutes, 0);

  const totalUsedMinutes =
    screenTime.studyUsedMinutes + screenTime.entertainmentUsedMinutes + systemMinutes;

  const remainingEntertainment = Math.max(
    0,
    screenTime.entertainmentLimitMinutes - screenTime.entertainmentUsedMinutes
  );

  const studyPercent = Math.min(
    100,
    Math.round((screenTime.studyUsedMinutes / Math.max(1, totalUsedMinutes)) * 100)
  );

  const policies = data?.policies || {
    curfewStart: '22:00',
    curfewEnd: '06:00',
    safeSearch: true,
    blockAdultGambling: true,
    blockSocialStudyHours: true,
    whitelistProtected: ['chinhphu.vn', '111.vn', '.edu.vn'],
  };

  const pendingRequestsList = (data?.requestsHistory || []).filter(
    (r) => r.status === 'PENDING'
  );
  const otpCode = String(data?.pairing?.otpCode || '').padEnd(8, '•');
  const maxWeeklyMinutes = Math.max(
    120,
    ...(data?.weeklyUsage || []).map((d) => d.minutes)
  );

  // Biểu đồ
  const overviewGaugeData = {
    labels: ['Đã giải trí', 'Còn lại'],
    datasets: [
      {
        data: [screenTime.entertainmentUsedMinutes, remainingEntertainment],
        backgroundColor: ['#2a2c33', '#eeeff3'],
        borderWidth: 0,
        cutout: '76%',
      },
    ],
  };

  const donutChartData = {
    labels: ['Học tập', 'Giải trí', 'Hệ thống'],
    datasets: [
      {
        data: [
          screenTime.studyUsedMinutes,
          screenTime.entertainmentUsedMinutes,
          systemMinutes,
        ],
        backgroundColor: ['#2a2c33', '#8a8d98', '#d6d8de'],
        borderWidth: 2,
      },
    ],
  };

  const barChartData = {
    labels: (data?.appUsageTop || []).map((app) => app.title || app.name),
    datasets: [
      {
        label: 'Thời lượng sử dụng (phút)',
        data: (data?.appUsageTop || []).map((app) => app.minutes),
        backgroundColor: (data?.appUsageTop || []).map((app) =>
          app.category === 'STUDY'
            ? '#2a2c33'
            : app.category === 'ENTERTAINMENT'
            ? '#8a8d98'
            : '#d6d8de'
        ),
        borderRadius: 8,
      },
    ],
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    if (authLoading) return;
    setAuthError('');
    setAuthLoading(true);
    const result =
      authMode === 'login'
        ? await onLogin(emailInput.trim(), passwordInput, totpInput.trim())
        : await onRegister(nameInput.trim(), emailInput.trim(), passwordInput);
    setAuthLoading(false);
    if (!result?.ok) {
      setAuthError(result?.message || 'Đăng nhập không thành công.');
      return;
    }
    setPasswordInput('');
    setTotpInput('');
    setActiveRoute('/dashboard');
  };

  const handleLogout = () => {
    onLogout();
    setActiveRoute('/login');
    setMobileMenuOpen(false);
  };

  // Xử lý Duyệt yêu cầu kèm lý do của Phụ huynh
  const triggerApproveWithReason = (reqId) => {
    if (isSpamClick(`approve-${reqId}`, 800)) return;
    const typedReason = (replyInputs[reqId] || '').trim();
    const finalReply = typedReason || 'Bố/Mẹ đồng ý yêu cầu của con.';
    onApproveRequest(reqId, finalReply);
    setReplyInputs((prev) => ({ ...prev, [reqId]: '' }));
  };

  // Xử lý Từ chối yêu cầu kèm lý do của Phụ huynh
  const triggerRejectWithReason = (reqId) => {
    if (isSpamClick(`reject-${reqId}`, 800)) return;
    const typedReason = (replyInputs[reqId] || '').trim();
    const finalReply = typedReason || 'Hôm nay đã muộn, mai con tiếp tục nhé.';
    onRejectRequest(reqId, finalReply);
    setReplyInputs((prev) => ({ ...prev, [reqId]: '' }));
  };

  // Lưu chỉnh sửa lý do phản hồi cho yêu cầu đã xử lý
  const handleSaveEditedReply = (e, reqId) => {
    e.preventDefault();
    if (!editingReplyText.trim()) return;
    if (onUpdateRequestReply) {
      onUpdateRequestReply(reqId, editingReplyText.trim());
    }
    setEditingReplyReqId(null);
    setEditingReplyText('');
  };

  // Thêm tên miền tùy chỉnh kèm lý do Chặn / Cho phép
  const handleSubmitDomain = (e) => {
    e.preventDefault();
    if (isSpamClick(`submit-domain-${customDomain.trim().toLowerCase()}`, 600)) return;
    const defaultReason =
      customAction === 'BLOCKED'
        ? 'Phụ huynh chặn để đảm bảo an toàn và tập trung học tập'
        : 'Phụ huynh cho phép truy cập phục vụ học tập & giải trí lành mạnh';

    const finalReason = customReason.trim() || defaultReason;
    const result = onAddCustomDomain(customDomain, customAction, finalReason);

    if (result) {
      showPolicyBanner(result);
      if (result.type === 'success') {
        setCustomDomain('');
        setCustomReason('');
      }
    }
  };

  // Lưu lý do mới cho Danh mục lọc web
  const handleSaveCategoryReason = (e, cat) => {
    if (e) e.preventDefault();
    const reasonToSave =
      editingCatReason.trim() ||
      cat.reason ||
      'Bảo vệ an toàn trên không gian mạng';
    onUpdateWebCategory(cat.id, cat.status, reasonToSave);
    setEditingCatId(null);
    setEditingCatReason('');
    showPolicyBanner({
      type: 'success',
      text: `Đã cập nhật lý do cho danh mục "${cat.name}": "${reasonToSave}"`,
    });
  };

  // Đổi trạng thái Chặn / Cho phép của Danh mục (bỏ qua nếu bấm trùng trạng thái hiện tại)
  const handleSelectCategoryStatus = (cat, newStatus) => {
    if (cat.status === newStatus && editingCatId !== cat.id) return;
    if (isSpamClick(`cat-${cat.id}-${newStatus}`, 400)) return;

    const reasonToUse =
      editingCatId === cat.id && editingCatReason.trim()
        ? editingCatReason.trim()
        : cat.reason || 'Bảo vệ an toàn trên không gian mạng';
    onUpdateWebCategory(cat.id, newStatus, reasonToUse);
    if (editingCatId === cat.id) {
      setEditingCatId(null);
      setEditingCatReason('');
    }
  };

  // Lưu lý do mới cho Tên miền trong bảng DNS
  const handleSaveDomainReason = (e, item) => {
    if (e) e.preventDefault();
    const reasonToSave =
      editingDomainReason.trim() ||
      item.reason ||
      'Chính sách tùy chỉnh của Phụ huynh';

    const handler = onUpdateDnsRule || onAddCustomDomain;
    const result = handler(item.domain, item.action, reasonToSave);
    setEditingDomainKey(null);
    setEditingDomainReason('');
    if (result) {
      showPolicyBanner(result);
    } else {
      showPolicyBanner({
        type: 'success',
        text: `Đã lưu lý do mới cho tên miền "${item.domain}": "${reasonToSave}"`,
      });
    }
  };

  // Đổi nhanh trạng thái Chặn <-> Cho phép của 1 tên miền (không bị lồng chuỗi lý do khi spam click)
  const handleToggleDomainAction = (item, rowKey) => {
    if (isSpamClick(`toggle-domain-${item.domain}`, 500)) return;

    const nextAction = item.action === 'BLOCKED' ? 'ALLOWED' : 'BLOCKED';
    const typedReason =
      editingDomainKey === rowKey ? editingDomainReason.trim() : '';

    const baseReason = stripAutoReasonWrapper(item.reason);
    const nextReason =
      typedReason ||
      (nextAction === 'ALLOWED'
        ? `Phụ huynh đã cho phép truy cập (${baseReason || 'An toàn'})`
        : `Phụ huynh đã chặn (${baseReason || 'Hạn chế truy cập'})`);

    const handler = onUpdateDnsRule || onAddCustomDomain;
    const result = handler(item.domain, nextAction, nextReason);
    if (result) {
      showPolicyBanner(result);
    }
    setEditingDomainKey(null);
    setEditingDomainReason('');
  };

  // Áp dụng nhanh chính sách mặc định cho trẻ 6–11 tuổi (Mục F2)
  const handleApplyPreset6To11 = (presetConfig) => {
    if (isSpamClick('preset-6-11', 800)) return;

    onUpdatePolicyField('agePreset6To11', presetConfig.ageGroup);

    showPolicyBanner({
      type: 'success',
      text: presetConfig.summaryText,
    });
  };

  const handleSelectRoute = (route) => {
    if (!isAuthenticated && route !== '/login') {
      setActiveRoute('/login');
      setMobileMenuOpen(false);
      if (onNotify) {
        onNotify('Vui lòng đăng nhập tài khoản Phụ huynh để sử dụng chức năng này.', 'error');
      }
      return;
    }
    setActiveRoute(route);
    setMobileMenuOpen(false);
  };

  // Khi đã đăng nhập: bỏ mục Đăng nhập / Đăng ký khỏi menu điều hướng
  const navItems = [
    {
      section: 'Hằng ngày',
      items: [
        {
          route: '/dashboard',
          short: 'Tổng quan',
          label: 'Tổng quan',
          sub: 'Thời gian & thiết bị',
          icon: LayoutDashboard,
          iconColor: 'text-blue-700',
          iconBg: 'bg-blue-50',
        },
        {
          route: '/requests',
          short: 'Yêu cầu',
          label: 'Yêu cầu từ con',
          sub: 'Xin thêm giờ & mở web',
          icon: MessageSquare,
          iconColor: 'text-blue-700',
          iconBg: 'bg-blue-50',
          badge: pendingRequestsList.length,
        },
        {
          route: '/tasks',
          short: 'Lời nhắn',
          label: 'Lời nhắn & Nhiệm vụ',
          sub: 'Nhắn khẩn, thưởng giờ, nhắc việc',
          icon: ClipboardList,
          iconColor: 'text-blue-700',
          iconBg: 'bg-blue-50',
        },
        {
          route: '/activity',
          short: 'Báo cáo',
          label: 'Báo cáo & Biểu đồ',
          sub: 'Thống kê sử dụng',
          icon: BarChart3,
          iconColor: 'text-blue-700',
          iconBg: 'bg-blue-50',
        },
      ],
    },
    {
      section: 'Luật cho con',
      items: [
        {
          route: '/policies',
          short: 'Luật dùng máy',
          label: 'Lọc web & Khung giờ',
          sub: 'Danh mục, tên miền & lý do',
          icon: Sliders,
          iconColor: 'text-blue-700',
          iconBg: 'bg-blue-50',
        },
        {
          route: '/logs',
          short: 'Nhật ký',
          label: 'Nhật ký thay đổi',
          sub: 'Lịch sử cập nhật luật',
          icon: History,
          iconColor: 'text-blue-700',
          iconBg: 'bg-blue-50',
        },
      ],
    },
    {
      section: 'Máy và tài khoản',
      items: [
        {
          route: '/devices/pair',
          short: 'Thiết bị',
          label: 'Kết nối thiết bị',
          sub: 'Mã ghép nối máy mới',
          icon: Link2,
          iconColor: 'text-blue-700',
          iconBg: 'bg-blue-50',
        },
        ...(!isAuthenticated
          ? [
              {
                route: '/login',
                label: 'Đăng nhập / Đăng ký',
                sub: 'Tài khoản Phụ huynh',
                icon: LogIn,
                iconColor: 'text-blue-700',
                iconBg: 'bg-blue-50',
              },
            ]
          : []),
      ],
    },
    // D5: chỉ tài khoản vai trò admin mới thấy mục quản trị (backend cũng chặn bằng require_admin)
    ...(isAuthenticated && data?.parent?.isAdmin
      ? [
          {
            section: 'Hệ thống',
            items: [
              {
                route: '/admin',
                short: 'Quản trị',
                label: 'Quản trị hệ thống',
                sub: 'Số liệu tổng hợp & mở khóa tài khoản',
                icon: ShieldCheck,
              },
            ],
          },
        ]
      : []),
  ];

  // 4 tab chính + 1 nút Menu trên thanh điều hướng đáy (Bottom Navigation) của Điện thoại
  const mobileBottomTabs = [
    {
      route: '/dashboard',
      label: 'Tổng quan',
      icon: LayoutDashboard,
      activeColor: 'text-blue-600',
    },
    {
      route: '/requests',
      label: 'Yêu cầu',
      icon: MessageSquare,
      activeColor: 'text-blue-600',
      badge: pendingRequestsList.length,
    },
    {
      route: '/activity',
      label: 'Báo cáo',
      icon: BarChart3,
      activeColor: 'text-blue-600',
    },
    {
      route: '/policies',
      label: 'Lọc web',
      icon: Sliders,
      activeColor: 'text-blue-600',
    },
  ];

  return {
    ...props,
    selectedRoute, setActiveRoute, mobileMenuOpen, setMobileMenuOpen, authMode, setAuthMode, nameInput, setNameInput, emailInput, setEmailInput, passwordInput, setPasswordInput, totpInput, setTotpInput, authError, setAuthError, authLoading, setAuthLoading, customDomain, setCustomDomain, customAction, setCustomAction, customReason, setCustomReason, policyMessage, setPolicyMessage, editingCatId, setEditingCatId, editingCatReason, setEditingCatReason, editingDomainKey, setEditingDomainKey, editingDomainReason, setEditingDomainReason, replyInputs, setReplyInputs, editingReplyReqId, setEditingReplyReqId, editingReplyText, setEditingReplyText, wipeConfirming, setWipeConfirming, consentChecked, setConsentChecked, countdown, setCountdown, prevParentEmail, setPrevParentEmail, prevOtpCode, setPrevOtpCode, activeRoute, showPolicyBanner, isSpamClick, parentEmail, rawOtpCode, formatCountdown, quickReasons, screenTime, systemMinutes, totalUsedMinutes, remainingEntertainment, studyPercent, policies, pendingRequestsList, otpCode, maxWeeklyMinutes, overviewGaugeData, donutChartData, barChartData, handleLoginSubmit, handleLogout, triggerApproveWithReason, triggerRejectWithReason, handleSaveEditedReply, handleSubmitDomain, handleSaveCategoryReason, handleSelectCategoryStatus, handleSaveDomainReason, handleToggleDomainAction, handleApplyPreset6To11, handleSelectRoute, navItems, mobileBottomTabs,
  };
}

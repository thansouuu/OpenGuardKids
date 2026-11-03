// File: frontend/src/components/defaultAppRules.js

export const DEFAULT_APP_RULES = [
  {
    id: 'app_1',
    exeName: 'valorant.exe',
    appName: 'Valorant (Riot Games)',
    category: 'GAME',
    action: 'BLOCKED',
    sha256: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    reason: 'Trò chơi bắn súng không phù hợp độ tuổi 6–11',
  },
  {
    id: 'app_2',
    exeName: 'robloxplayerbeta.exe',
    appName: 'Roblox Player',
    category: 'GAME',
    action: 'LIMIT',
    sha256: '8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4',
    reason: 'Chỉ mở trong khung giờ giải trí cuối tuần',
  },
  {
    id: 'app_3',
    exeName: 'scratch desktop.exe',
    appName: 'Scratch 3 Desktop (MIT)',
    category: 'EDUCATION',
    action: 'ALLOWED',
    sha256: '2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae',
    reason: 'Ứng dụng học lập trình kéo thả ở trường',
  },
  {
    id: 'app_4',
    exeName: 'zalo.exe',
    appName: 'Zalo PC',
    category: 'SOCIAL',
    action: 'LIMIT',
    sha256: '4b227777d4dd1fc61c6f884f48641d02b4d121d3fd328cb08b5531fcacdabf8a',
    reason: 'Hạn chế nhắn tin trong giờ tự học buổi tối',
  },
];


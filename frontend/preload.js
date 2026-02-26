const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electron', {
  platform: process.platform,
  isDev: process.env.NODE_ENV === 'development',

  // Config
  getConfig: () => ipcRenderer.invoke('get-config'),

  // Setup page APIs
  selectFile: () => ipcRenderer.invoke('select-file'),
  uploadContext: (options) => ipcRenderer.invoke('upload-context', options),
  validateApiKey: (serverUrl, apiKey) => ipcRenderer.invoke('validate-api-key', { serverUrl, apiKey }),
  resizeWindow: (height) => ipcRenderer.send('resize-setup-window', { height }),

  // Analysis page APIs
  getAnalysisData: () => ipcRenderer.invoke('get-analysis-data'),
  getPermissions: () => ipcRenderer.invoke('get-permissions'),
  startInterview: (options) => ipcRenderer.invoke('start-interview', options),

  // Overlay page APIs
  onOverlayText: (callback) => {
    ipcRenderer.on('overlay-text', (_event, text) => callback(text));
  },
  onOverlayAnalysis: (callback) => {
    ipcRenderer.on('overlay-analysis', (_event, data) => callback(data));
  },
  onSystemMessage: (callback) => {
    ipcRenderer.on('system-message', (_event, text) => callback(text));
  },
  onStartAudioCapture: (callback) => {
    ipcRenderer.on('start-audio-capture', (_event, config) => callback(config));
  },
  onTestMode: (callback) => {
    ipcRenderer.on('test-mode', () => callback());
  },
  sendAudio: (audioData) => {
    ipcRenderer.send('send-audio', audioData);
  },

  // Control window APIs
  stopInterview: () => ipcRenderer.invoke('stop-interview'),
  analyzeNow: () => ipcRenderer.invoke('analyze-now'),
  startWindowDrag: () => ipcRenderer.send('start-window-drag'),
  moveWindow: (deltaX, deltaY) => ipcRenderer.send('move-window', { deltaX, deltaY }),

  // Add user window APIs
  openAddUser: () => ipcRenderer.invoke('open-add-user'),
  closeAddUser: () => ipcRenderer.invoke('close-add-user'),
  createUser: (userData) => ipcRenderer.invoke('create-user', userData),
  getOrganizations: () => ipcRenderer.invoke('get-organizations'),

  // Organizations management window APIs
  openOrganizationsWindow: () => ipcRenderer.invoke('open-organizations-window'),
  closeOrganizationsWindow: () => ipcRenderer.invoke('close-organizations-window'),
  createOrganization: (orgData) => ipcRenderer.invoke('create-organization', orgData),
  updateOrganization: (orgId, orgData) => ipcRenderer.invoke('update-organization', orgId, orgData),
  deleteOrganization: (orgId) => ipcRenderer.invoke('delete-organization', orgId),
  addOrganizationTeam: (orgId, teamName) => ipcRenderer.invoke('add-organization-team', orgId, teamName),
  removeOrganizationTeam: (orgId, teamName) => ipcRenderer.invoke('remove-organization-team', orgId, teamName),
  getPositions: (orgId) => ipcRenderer.invoke('get-positions', orgId),
  createPosition: (orgId, positionData) => ipcRenderer.invoke('create-position', orgId, positionData),
  deletePosition: (positionId) => ipcRenderer.invoke('delete-position', positionId),

  // Users management window APIs
  openUsersWindow: () => ipcRenderer.invoke('open-users-window'),
  closeUsersWindow: () => ipcRenderer.invoke('close-users-window'),
  getUsers: () => ipcRenderer.invoke('get-users'),
  createUserOnly: (userData) => ipcRenderer.invoke('create-user-only', userData),
  updateUser: (userId, userData) => ipcRenderer.invoke('update-user', userId, userData),
  deleteUser: (userId) => ipcRenderer.invoke('delete-user', userId),
  getApiKeys: (userId) => ipcRenderer.invoke('get-api-keys', userId),
  createApiKey: (keyData) => ipcRenderer.invoke('create-api-key', keyData),
  deleteApiKey: (keyId) => ipcRenderer.invoke('delete-api-key', keyId)
});

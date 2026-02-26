// Setup page - context file upload

document.addEventListener('DOMContentLoaded', async () => {
  const chooseFileBtn = document.getElementById('choose-file-btn');
  const fileNameSpan = document.getElementById('file-name');
  const uploadBtn = document.getElementById('upload-btn');
  const status = document.getElementById('status');

  // Manage users button
  const manageUsersBtn = document.getElementById('manage-users-btn');

  // Manage organizations button
  const manageOrgsBtn = document.getElementById('manage-orgs-btn');

  // Modal elements
  const modal = document.getElementById('api-key-modal');
  const settingsBtn = document.getElementById('settings-btn');
  const closeModalBtn = document.getElementById('close-modal');
  const saveSettingsBtn = document.getElementById('save-api-key');
  const serverUrlInput = document.getElementById('server-url');
  const apiKeyInput = document.getElementById('api-key');
  const toggleApiKeyBtn = document.getElementById('toggle-api-key');
  const validateApiKeyBtn = document.getElementById('validate-api-key');
  const validationStatus = document.getElementById('validation-status');

  // New configuration elements
  const chooseSystemPromptBtn = document.getElementById('choose-system-prompt-btn');
  const systemPromptFileNameSpan = document.getElementById('system-prompt-file-name');
  const analysisModelInput = document.getElementById('analysis-model');
  const analysisModeSelect = document.getElementById('analysis-mode');
  const analysisCadenceInput = document.getElementById('analysis-cadence');
  const utterancesBetweenInput = document.getElementById('utterances-between');
  const contextUtterancesInput = document.getElementById('context-utterances');

  let selectedFilePath = null;
  let userPermissions = [];

  // Check if user can upload (has manage_sessions permission)
  const canUpload = () => {
    return userPermissions.includes('manage_sessions');
  };

  // Check if user can manage users
  const canManageUsers = () => {
    return userPermissions.includes('manage_users');
  };

  // Check if user can manage organizations
  const canManageOrganizations = () => {
    return userPermissions.includes('manage_context');
  };

  // Update manage users button visibility based on permissions
  const updateManageUsersButton = () => {
    const canManage = canManageUsers();
    if (canManage) {
      manageUsersBtn.style.display = 'block';
    } else {
      manageUsersBtn.style.display = 'none';
    }
  };

  // Update manage organizations button visibility based on permissions
  const updateManageOrgsButton = () => {
    const canManage = canManageOrganizations();
    if (canManage) {
      manageOrgsBtn.style.display = 'block';
    } else {
      manageOrgsBtn.style.display = 'none';
    }
  };

  // Update upload button state based on file selection and permissions
  const updateUploadButton = () => {
    if (selectedFilePath && canUpload()) {
      uploadBtn.disabled = false;
      uploadBtn.title = '';
    } else if (selectedFilePath && !canUpload()) {
      uploadBtn.disabled = true;
      uploadBtn.title = 'You do not have permission to create sessions';
    } else {
      uploadBtn.disabled = true;
      uploadBtn.title = '';
    }
  };

  // Saved settings
  let savedServerUrl = '';
  let savedApiKey = '';
  let savedSystemPromptFile = null;
  let savedAnalysisModel = '';
  let savedAnalysisMode = 'standard';
  let savedAnalysisCadence = 20;
  let savedUtterancesBetween = 8;
  let savedContextUtterances = 30;

  // Load saved config
  const config = await window.electron.getConfig();
  savedServerUrl = config.serverUrl || 'http://localhost:8000';
  savedApiKey = config.apiKey || '';
  savedSystemPromptFile = config.systemPromptFile || null;
  savedAnalysisModel = config.analysisModel || 'gemini-2.5-flash-lite';
  savedAnalysisMode = config.analysisMode || 'standard';
  savedAnalysisCadence = config.analysisCadence ?? 20;
  savedUtterancesBetween = config.utterancesBetween ?? 8;
  savedContextUtterances = config.contextUtterances ?? 30;

  // Populate inputs with saved values
  serverUrlInput.value = savedServerUrl;
  apiKeyInput.value = savedApiKey;
  analysisModelInput.value = savedAnalysisModel;
  analysisModeSelect.value = savedAnalysisMode;
  analysisCadenceInput.value = savedAnalysisCadence;
  utterancesBetweenInput.value = savedUtterancesBetween;
  contextUtterancesInput.value = savedContextUtterances;
  if (savedSystemPromptFile) {
    systemPromptFileNameSpan.textContent = savedSystemPromptFile.name;
  }

  // Hide manage users button initially
  updateManageUsersButton();
  updateManageOrgsButton();

  // Silently fetch JWT token on startup if credentials are saved
  if (savedServerUrl && savedApiKey) {
    try {
      const result = await window.electron.validateApiKey(savedServerUrl, savedApiKey);
      if (result.success) {
        userPermissions = result.permissions || [];
        updateUploadButton();
        updateManageUsersButton();
        updateManageOrgsButton();
      }
    } catch (err) {
      // Silent failure - user can manually validate via settings
      console.log('Silent JWT fetch failed:', err.message);
    }
  }

  // Open users management window
  manageUsersBtn.addEventListener('click', async () => {
    if (!savedApiKey) {
      status.textContent = 'Please configure API key first (⚙️)';
      status.style.color = '#f87171';
      setTimeout(() => {
        if (status.textContent === 'Please configure API key first (⚙️)') {
          status.textContent = '';
        }
      }, 2000);
      return;
    }

    const result = await window.electron.openUsersWindow();
    if (result.error) {
      status.textContent = result.error;
      status.style.color = '#f87171';
      setTimeout(() => {
        status.textContent = '';
      }, 3000);
    }
  });

  // Open organizations management window
  manageOrgsBtn.addEventListener('click', async () => {
    if (!savedApiKey) {
      status.textContent = 'Please configure API key first (⚙️)';
      status.style.color = '#f87171';
      setTimeout(() => {
        if (status.textContent === 'Please configure API key first (⚙️)') {
          status.textContent = '';
        }
      }, 2000);
      return;
    }

    const result = await window.electron.openOrganizationsWindow();
    if (result.error) {
      status.textContent = result.error;
      status.style.color = '#f87171';
      setTimeout(() => {
        status.textContent = '';
      }, 3000);
    }
  });

  // Open modal
  settingsBtn.addEventListener('click', () => {
    window.electron.resizeWindow(600);
    serverUrlInput.value = savedServerUrl;
    apiKeyInput.value = savedApiKey;
    apiKeyInput.type = 'password';
    toggleApiKeyBtn.textContent = '👁';
    analysisModelInput.value = savedAnalysisModel;
    analysisModeSelect.value = savedAnalysisMode;
    analysisCadenceInput.value = savedAnalysisCadence;
    utterancesBetweenInput.value = savedUtterancesBetween;
    contextUtterancesInput.value = savedContextUtterances;
    if (savedSystemPromptFile) {
      systemPromptFileNameSpan.textContent = savedSystemPromptFile.name;
    } else {
      systemPromptFileNameSpan.textContent = 'No file selected';
    }
    modal.classList.add('visible');
  });

  // Close modal
  const closeModal = () => {
    modal.classList.remove('visible');
    window.electron.resizeWindow(340);
  };

  closeModalBtn.addEventListener('click', closeModal);

  // Close modal when clicking outside
  modal.addEventListener('click', (e) => {
    if (e.target === modal) {
      closeModal();
    }
  });

  // Choose system prompt file
  chooseSystemPromptBtn.addEventListener('click', async () => {
    const result = await window.electron.selectFile();
    if (result) {
      savedSystemPromptFile = { path: result.path, name: result.name };
      systemPromptFileNameSpan.textContent = result.name;
    }
  });

  // Save settings
  saveSettingsBtn.addEventListener('click', () => {
    savedServerUrl = serverUrlInput.value.trim();
    savedApiKey = apiKeyInput.value.trim();
    savedAnalysisModel = analysisModelInput.value.trim() || 'gemini-2.5-flash-lite';
    savedAnalysisMode = analysisModeSelect.value;
    savedAnalysisCadence = parseInt(analysisCadenceInput.value, 10) || 20;
    savedUtterancesBetween = parseInt(utterancesBetweenInput.value, 10) || 8;
    savedContextUtterances = parseInt(contextUtterancesInput.value, 10) || 30;
    closeModal();
    status.textContent = 'Settings saved';
    status.style.color = '#4ade80';
    setTimeout(() => {
      if (status.textContent === 'Settings saved') {
        status.textContent = '';
      }
    }, 2000);
  });

  // Toggle API key visibility
  toggleApiKeyBtn.addEventListener('click', () => {
    if (apiKeyInput.type === 'password') {
      apiKeyInput.type = 'text';
      toggleApiKeyBtn.textContent = '🙈';
    } else {
      apiKeyInput.type = 'password';
      toggleApiKeyBtn.textContent = '👁';
    }
  });

  // Validate API key
  validateApiKeyBtn.addEventListener('click', async () => {
    const serverUrl = serverUrlInput.value.trim();
    const apiKey = apiKeyInput.value.trim();

    if (!serverUrl || !apiKey) {
      validationStatus.textContent = 'Please enter both server URL and API key';
      validationStatus.style.color = '#f87171';
      return;
    }

    validateApiKeyBtn.disabled = true;
    validationStatus.textContent = 'Validating...';
    validationStatus.style.color = '#a0a0a0';

    try {
      const result = await window.electron.validateApiKey(serverUrl, apiKey);

      if (result.success) {
        // Store permissions from validation result
        userPermissions = result.permissions || [];

        if (canUpload()) {
          validationStatus.textContent = '✓ API key is valid';
          validationStatus.style.color = '#4ade80';
        } else {
          validationStatus.textContent = '✓ Valid, but no session permission';
          validationStatus.style.color = '#fbbf24';
        }

        // Update saved values
        savedServerUrl = serverUrl;
        savedApiKey = apiKey;

        // Update upload button state
        updateUploadButton();
        // Update manage users button visibility
        updateManageUsersButton();
        // Update manage organizations button visibility
        updateManageOrgsButton();
      } else {
        validationStatus.textContent = `✗ ${result.message}`;
        validationStatus.style.color = '#f87171';
      }
    } catch (err) {
      validationStatus.textContent = `✗ Error: ${err.message}`;
      validationStatus.style.color = '#f87171';
    } finally {
      validateApiKeyBtn.disabled = false;
    }
  });

  // Handle file selection
  chooseFileBtn.addEventListener('click', async () => {
    const result = await window.electron.selectFile();
    if (result) {
      selectedFilePath = result.path;
      fileNameSpan.textContent = result.name;
      updateUploadButton();

      // Show warning if no permission
      if (!canUpload() && savedApiKey) {
        status.textContent = 'You do not have permission to create sessions';
        status.style.color = '#f87171';
      }
    }
  });

  // Handle upload
  uploadBtn.addEventListener('click', async () => {
    if (!selectedFilePath) return;

    if (!savedServerUrl || !savedApiKey) {
      status.textContent = 'Please configure server URL and API key in settings (⚙️)';
      status.style.color = '#f87171';
      return;
    }

    if (!canUpload()) {
      status.textContent = 'You do not have permission to create sessions';
      status.style.color = '#f87171';
      return;
    }

    uploadBtn.disabled = true;
    status.textContent = 'Uploading and analyzing...';
    status.style.color = '#a0a0a0';

    try {
      const result = await window.electron.uploadContext({
        filePath: selectedFilePath,
        serverUrl: savedServerUrl,
        apiKey: savedApiKey,
        systemPromptFile: savedSystemPromptFile?.path || null,
        analysisModel: savedAnalysisModel,
        analysisMode: savedAnalysisMode,
        analysisCadence: savedAnalysisCadence,
        utterancesBetween: savedUtterancesBetween,
        contextUtterances: savedContextUtterances
      });

      if (result.error) {
        status.textContent = `Error: ${result.error}`;
        status.style.color = '#f87171';
        updateUploadButton();
      }
      // Success - main process will open analysis window
    } catch (err) {
      status.textContent = `Error: ${err.message}`;
      status.style.color = '#f87171';
      updateUploadButton();
    }
  });
});

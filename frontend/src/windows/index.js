const { BrowserWindow, screen } = require('electron');
const path = require('path');
const state = require('../state');

// Window: Setup (file upload)
const createSetupWindow = () => {
  if (state.windows.setup && !state.windows.setup.isDestroyed()) {
    state.windows.setup.close();
  }

  state.windows.setup = new BrowserWindow({
    width: 500,
    height: 340,
    webPreferences: {
      preload: path.join(__dirname, '../../preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    titleBarStyle: 'hiddenInset',
    resizable: false,
    show: false
  });

  state.windows.setup.loadFile('setup.html');

  state.windows.setup.once('ready-to-show', () => {
    state.windows.setup.show();
  });

  state.windows.setup.on('closed', () => {
    state.windows.setup = null;
  });
};

// Window: Analysis (shows initial_analysis, select mic, start interview)
const createAnalysisWindow = () => {
  if (state.windows.analysis && !state.windows.analysis.isDestroyed()) {
    state.windows.analysis.close();
  }

  state.windows.analysis = new BrowserWindow({
    width: 600,
    height: 700,
    webPreferences: {
      preload: path.join(__dirname, '../../preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    titleBarStyle: 'hiddenInset',
    resizable: true,
    show: false
  });

  state.windows.analysis.loadFile('analysis.html');

  state.windows.analysis.once('ready-to-show', () => {
    state.windows.analysis.show();
  });

  state.windows.analysis.on('closed', () => {
    state.windows.analysis = null;
  });
};

// Window: Overlay (transparent, full screen)
const createOverlayWindow = () => {
  if (state.windows.overlay && !state.windows.overlay.isDestroyed()) {
    state.windows.overlay.close();
  }

  const primaryDisplay = screen.getPrimaryDisplay();
  const { width, height } = primaryDisplay.size;

  state.windows.overlay = new BrowserWindow({
    width: width,
    height: height,
    x: 0,
    y: 0,
    webPreferences: {
      preload: path.join(__dirname, '../../preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    transparent: true,
    frame: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    hasShadow: false,
    resizable: false,
    focusable: false,
  });

  state.windows.overlay.setIgnoreMouseEvents(true, { forward: true });
  state.windows.overlay.setAlwaysOnTop(true, 'floating');
  state.windows.overlay.setVisibleOnAllWorkspaces(true);
  state.windows.overlay.setBounds({ x: 0, y: 0, width, height });

  state.windows.overlay.loadFile('overlay.html');

  state.windows.overlay.on('closed', () => {
    state.windows.overlay = null;
  });
};

// Window: Control (draggable stop button)
const createControlWindow = () => {
  if (state.windows.control && !state.windows.control.isDestroyed()) {
    state.windows.control.destroy();
  }

  const primaryDisplay = screen.getPrimaryDisplay();
  const { width: screenWidth, height: screenHeight } = primaryDisplay.size;
  const windowWidth = 160;
  const windowHeight = 165;

  state.windows.control = new BrowserWindow({
    x: Math.round((screenWidth - windowWidth) / 2),
    y: screenHeight - windowHeight - 100,
    width: windowWidth,
    height: windowHeight,
    webPreferences: {
      preload: path.join(__dirname, '../../preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    transparent: true,
    frame: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    hasShadow: true,
    resizable: false,
    minimizable: false,
    maximizable: false,
    closable: false
  });

  state.windows.control.setAlwaysOnTop(true, 'floating');
  state.windows.control.setVisibleOnAllWorkspaces(true);
  state.windows.control.loadFile('control.html');

  state.windows.control.on('closed', () => {
    state.windows.control = null;
  });
};

// Window: Add User (create new users with permissions)
const createAddUserWindow = () => {
  if (state.windows.addUser && !state.windows.addUser.isDestroyed()) {
    state.windows.addUser.close();
  }

  state.windows.addUser = new BrowserWindow({
    width: 500,
    height: 480,
    webPreferences: {
      preload: path.join(__dirname, '../../preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    titleBarStyle: 'hiddenInset',
    resizable: false,
    show: false
  });

  state.windows.addUser.loadFile('adduser.html');

  state.windows.addUser.once('ready-to-show', () => {
    state.windows.addUser.show();
  });

  state.windows.addUser.on('closed', () => {
    state.windows.addUser = null;
  });
};

// Window: Users Management (list users and manage API keys)
const createUsersWindow = () => {
  if (state.windows.users && !state.windows.users.isDestroyed()) {
    state.windows.users.close();
  }

  state.windows.users = new BrowserWindow({
    width: 700,
    height: 600,
    webPreferences: {
      preload: path.join(__dirname, '../../preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    titleBarStyle: 'hiddenInset',
    resizable: true,
    show: false
  });

  state.windows.users.loadFile('users.html');

  state.windows.users.once('ready-to-show', () => {
    state.windows.users.show();
  });

  state.windows.users.on('closed', () => {
    state.windows.users = null;
  });
};

// Window: Organizations Management (list organizations and manage teams)
const createOrganizationsWindow = () => {
  if (state.windows.organizations && !state.windows.organizations.isDestroyed()) {
    state.windows.organizations.close();
  }

  state.windows.organizations = new BrowserWindow({
    width: 700,
    height: 600,
    webPreferences: {
      preload: path.join(__dirname, '../../preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    },
    titleBarStyle: 'hiddenInset',
    resizable: true,
    show: false
  });

  state.windows.organizations.loadFile('organizations.html');

  state.windows.organizations.once('ready-to-show', () => {
    state.windows.organizations.show();
  });

  state.windows.organizations.on('closed', () => {
    state.windows.organizations = null;
  });
};

module.exports = {
  createSetupWindow,
  createAnalysisWindow,
  createOverlayWindow,
  createControlWindow,
  createAddUserWindow,
  createUsersWindow,
  createOrganizationsWindow
};

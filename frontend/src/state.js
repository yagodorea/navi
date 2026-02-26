// Shared application state
module.exports = {
  // Window references
  windows: {
    setup: null,
    analysis: null,
    overlay: null,
    control: null,
    addUser: null,
    users: null,
    organizations: null
  },

  // WebSocket connection
  ws: null,

  // Session data from API response
  sessionData: null,

  // JWT token data
  jwtToken: null,
  jwtPermissions: [],

  // Audio tracking
  audioSendCount: 0,

  // Window dragging
  dragStartPos: null,

  // Cleanup function
  cleanup() {
    Object.keys(this.windows).forEach(key => {
      if (this.windows[key] && !this.windows[key].isDestroyed()) {
        this.windows[key].destroy();
        this.windows[key] = null;
      }
    });

    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }

    this.sessionData = null;
    this.audioSendCount = 0;
    this.dragStartPos = null;
  }
};

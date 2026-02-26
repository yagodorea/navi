const { ipcMain } = require('electron');
const { loadConfig } = require('../services/config');
const { createOrganizationsWindow } = require('../windows');
const state = require('../state');

const registerOrganizationsHandlers = () => {
  // Get organizations list
  ipcMain.handle('get-organizations', async () => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated' };
      }

      const response = await fetch(`${serverUrl}/organizations`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        const errorText = await response.text();
        return { error: `Failed to fetch organizations: ${response.status}` };
      }

      const data = await response.json();
      return { success: true, organizations: data };
    } catch (err) {
      console.error('Get organizations error:', err);
      return { error: err.message };
    }
  });

  // Create organization
  ipcMain.handle('create-organization', async (_event, { name, size, website }) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const body = { name };
      if (size !== undefined) body.size = size;
      if (website) body.website = website;

      const response = await fetch(`${serverUrl}/organizations`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to create organizations.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();
      return { success: true, organization: data };
    } catch (err) {
      console.error('Create organization error:', err);
      return { error: err.message };
    }
  });

  // Update organization
  ipcMain.handle('update-organization', async (_event, orgId, { name, size, website }) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const body = {};
      if (name !== undefined) body.name = name;
      if (size !== undefined) body.size = size;
      if (website !== undefined) body.website = website;

      const response = await fetch(`${serverUrl}/organizations/${orgId}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to update organizations.' };
        }
        if (response.status === 404) {
          return { error: 'Organization not found.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();
      return { success: true, organization: data };
    } catch (err) {
      console.error('Update organization error:', err);
      return { error: err.message };
    }
  });

  // Delete organization
  ipcMain.handle('delete-organization', async (_event, orgId) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const response = await fetch(`${serverUrl}/organizations/${orgId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to delete organizations.' };
        }
        if (response.status === 404) {
          return { error: 'Organization not found.' };
        }
        return { error: `Server error: ${response.status}` };
      }

      return { success: true };
    } catch (err) {
      console.error('Delete organization error:', err);
      return { error: err.message };
    }
  });

  // Add team to organization
  ipcMain.handle('add-organization-team', async (_event, orgId, teamName) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const response = await fetch(`${serverUrl}/organizations/${orgId}/teams`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify({ name: teamName })
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to modify organizations.' };
        }
        if (response.status === 404) {
          return { error: 'Organization not found.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      const data = await response.json();
      return { success: true, organization: data };
    } catch (err) {
      console.error('Add team error:', err);
      return { error: err.message };
    }
  });

  // Remove team from organization
  ipcMain.handle('remove-organization-team', async (_event, orgId, teamName) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const response = await fetch(`${serverUrl}/organizations/${orgId}/teams/${encodeURIComponent(teamName)}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to modify organizations.' };
        }
        if (response.status === 404) {
          return { error: 'Organization or team not found.' };
        }
        return { error: `Server error: ${response.status}` };
      }

      const data = await response.json();
      return { success: true, organization: data };
    } catch (err) {
      console.error('Remove team error:', err);
      return { error: err.message };
    }
  });

  // Open organizations window
  ipcMain.handle('open-organizations-window', () => {
    const permissions = state.sessionData?.permissions || state.jwtPermissions || [];
    if (!permissions.includes('manage_context')) {
      return { error: 'You do not have permission to manage organizations' };
    }

    createOrganizationsWindow();
    return { success: true };
  });

  // Close organizations window
  ipcMain.handle('close-organizations-window', () => {
    if (state.windows.organizations && !state.windows.organizations.isDestroyed()) {
      state.windows.organizations.close();
    }
    return { success: true };
  });

  // Get positions for an organization
  ipcMain.handle('get-positions', async (_event, orgId) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated' };
      }

      const response = await fetch(`${serverUrl}/organizations/${orgId}/positions`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        return { error: `Failed to fetch positions: ${response.status}` };
      }

      const data = await response.json();
      return { success: true, positions: data };
    } catch (err) {
      console.error('Get positions error:', err);
      return { error: err.message };
    }
  });

  // Create position in an organization
  ipcMain.handle('create-position', async (_event, orgId, { name, description, teamId }) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const body = { name, organization_id: orgId };
      if (description !== undefined) body.description = description;
      if (teamId !== undefined) body.team_id = teamId;

      const response = await fetch(`${serverUrl}/organizations/${orgId}/positions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${state.jwtToken}`,
        },
        body: JSON.stringify(body)
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to create positions.' };
        }
        const errorText = await response.text();
        return { error: `Server error: ${response.status} - ${errorText}` };
      }

      // Fetch updated positions list
      const positionsResponse = await fetch(`${serverUrl}/organizations/${orgId}/positions`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      const positions = await positionsResponse.json();
      return { success: true, positions };
    } catch (err) {
      console.error('Create position error:', err);
      return { error: err.message };
    }
  });

  // Delete position
  ipcMain.handle('delete-position', async (_event, positionId) => {
    try {
      const config = loadConfig();
      const serverUrl = config.serverUrl || 'http://localhost:8000';

      if (!state.jwtToken) {
        return { error: 'Not authenticated. Please validate your API key first.' };
      }

      const response = await fetch(`${serverUrl}/positions/${positionId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${state.jwtToken}`,
        }
      });

      if (!response.ok) {
        if (response.status === 401) {
          return { error: 'Authentication failed. Please re-validate your API key.' };
        }
        if (response.status === 403) {
          return { error: 'You do not have permission to delete positions.' };
        }
        if (response.status === 404) {
          return { error: 'Position not found.' };
        }
        return { error: `Server error: ${response.status}` };
      }

      return { success: true };
    } catch (err) {
      console.error('Delete position error:', err);
      return { error: err.message };
    }
  });
};

module.exports = { registerOrganizationsHandlers };

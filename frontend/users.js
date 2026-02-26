// Users management page - list users and manage API keys

document.addEventListener('DOMContentLoaded', async () => {
    const backBtn = document.getElementById('back-btn');
    const addUserBtn = document.getElementById('add-user-btn');
    const searchInput = document.getElementById('search-input');
    const usersList = document.getElementById('users-list');
    const statusEl = document.getElementById('status');

    // User modal elements
    const userModal = document.getElementById('user-modal');
    const userModalTitle = document.getElementById('user-modal-title');
    const userIdInput = document.getElementById('user-id');
    const userNameInput = document.getElementById('user-name');
    const userEmailInput = document.getElementById('user-email');
    const userOrgSearchInput = document.getElementById('user-org-search');
    const userOrgIdInput = document.getElementById('user-org-id');
    const orgDropdown = document.getElementById('org-dropdown');
    const userTeamSearchInput = document.getElementById('user-team-search');
    const userTeamInput = document.getElementById('user-team');
    const teamDropdown = document.getElementById('team-dropdown');
    const saveUserBtn = document.getElementById('save-user-btn');

    // API Key modal elements
    const apikeyModal = document.getElementById('apikey-modal');
    const apikeyUserIdInput = document.getElementById('apikey-user-id');
    const apikeyOrgIdInput = document.getElementById('apikey-org-id');
    const apikeyNameInput = document.getElementById('apikey-name');
    const apikeyRateLimitInput = document.getElementById('apikey-rate-limit');
    const createApikeyBtn = document.getElementById('create-apikey-btn');

    // API Key Created modal elements
    const apikeyCreatedModal = document.getElementById('apikey-created-modal');
    const createdApiKeyEl = document.getElementById('created-api-key');
    const copyApikeyBtn = document.getElementById('copy-apikey-btn');

    // Confirm modal elements
    const confirmModal = document.getElementById('confirm-modal');
    const confirmTitle = document.getElementById('confirm-title');
    const confirmMessage = document.getElementById('confirm-message');
    const confirmDeleteBtn = document.getElementById('confirm-delete-btn');

    // Data
    let users = [];
    let organizations = [];
    let apiKeysByUser = {};
    let filteredOrgs = [];
    let highlightedOrgIndex = -1;
    let filteredTeams = [];
    let highlightedTeamIndex = -1;
    let pendingDeleteAction = null;

    // Show status message
    const showStatus = (message, type = 'success') => {
        statusEl.textContent = message;
        statusEl.className = `status-message visible ${type}`;
        setTimeout(() => {
            statusEl.classList.remove('visible');
        }, 3000);
    };

    // Load users from API
    const loadUsers = async () => {
        try {
            const result = await window.electron.getUsers();
            if (result.success) {
                users = result.users || [];
                // Store API keys from user objects
                users.forEach(user => {
                    if (user.api_keys) {
                        apiKeysByUser[user.id] = user.api_keys;
                    }
                });
                renderUsers();
            } else {
                showStatus(result.error || 'Failed to load users', 'error');
            }
        } catch (err) {
            showStatus(`Error: ${err.message}`, 'error');
        }
    };

    // Load organizations for dropdown
    const loadOrganizations = async () => {
        try {
            const result = await window.electron.getOrganizations();
            if (result.success) {
                organizations = result.organizations || [];
                filteredOrgs = [...organizations];
            }
        } catch (err) {
            console.error('Error loading organizations:', err);
        }
    };

    // Load API keys for a user
    const loadApiKeysForUser = async (userId) => {
        try {
            const result = await window.electron.getApiKeys(userId);
            if (result.success) {
                apiKeysByUser[userId] = result.apiKeys || [];
                return apiKeysByUser[userId];
            }
        } catch (err) {
            console.error('Error loading API keys:', err);
        }
        return [];
    };

    // Get initials from name
    const getInitials = (name) => {
        return name
            .split(' ')
            .map(part => part[0])
            .join('')
            .toUpperCase()
            .slice(0, 2);
    };

    // Format date
    const formatDate = (timestamp) => {
        const date = new Date(timestamp * 1000);
        return date.toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric'
        });
    };

    // Get teams for selected organization
    const getTeamsForOrg = (orgId) => {
        const org = organizations.find(o => o.id === orgId);
        return org && org.teams ? org.teams : [];
    };

    // Render users list
    const renderUsers = () => {
        const searchTerm = searchInput.value.toLowerCase();
        const filteredUsers = users.filter(user =>
            user.name.toLowerCase().includes(searchTerm) ||
            user.email.toLowerCase().includes(searchTerm)
        );

        if (filteredUsers.length === 0) {
            usersList.innerHTML = `<div class="empty-state">${users.length === 0 ? 'No users found. Click "Add User" to create one.' : 'No users match your search.'}</div>`;
            return;
        }

        usersList.innerHTML = filteredUsers.map(user => {
            console.log(user)
            const keyCount = apiKeysByUser[user.id] ? apiKeysByUser[user.id].length : 0;
            return `
      <div class="user-card" data-user-id="${user.id}">
        <div class="user-header" data-action="toggle" data-user-id="${user.id}">
          <div class="user-avatar">${getInitials(user.name)}</div>
          <div class="user-info">
            <div class="user-name">${escapeHtml(user.name)}</div>
            <div class="user-email">${escapeHtml(user.email)}</div>
          </div>
          <div class="user-meta">
            <span class="user-org">${escapeHtml(user.organization?.name || user.org_id)}</span>
            ${user.team ? `<span class="user-team">${escapeHtml(user.team.name)}</span>` : ''}
            <span class="user-keys-count" id="keys-count-${user.id}">${keyCount} key${keyCount !== 1 ? 's' : ''}</span>
          </div>
          <div class="user-actions">
            <button class="edit-btn" data-action="edit" data-user-id="${user.id}">Edit</button>
            <button class="delete-btn" data-action="delete" data-user-id="${user.id}" data-user-name="${escapeHtml(user.name)}">Delete</button>
          </div>
          <span class="expand-icon">&#9662;</span>
        </div>
        <div class="user-details" id="details-${user.id}">
          <div class="api-keys-section">
            <div class="api-keys-header">
              <h3>API Keys</h3>
              <button class="add-key-btn" data-action="add-key" data-user-id="${user.id}" data-org-id="${user.org_id}">+ Add Key</button>
            </div>
            <div class="api-keys-list" id="keys-list-${user.id}">
              <div class="no-keys">Loading...</div>
            </div>
          </div>
        </div>
      </div>
      `;
        }).join('');
    };

    // Escape HTML to prevent XSS
    const escapeHtml = (text) => {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    };

    // Toggle user details and load API keys
    const toggleUserDetails = async (userId) => {
        const card = document.querySelector(`.user-card[data-user-id="${userId}"]`);
        const wasExpanded = card.classList.contains('expanded');

        // Close all other expanded cards
        document.querySelectorAll('.user-card.expanded').forEach(c => {
            c.classList.remove('expanded');
        });

        if (!wasExpanded) {
            card.classList.add('expanded');

            // API keys are already loaded with users, just render them
            renderApiKeys(userId, apiKeysByUser[userId] || []);
        }
    };

    // Render API keys for a user
    const renderApiKeys = (userId, keys) => {
        const keysList = document.getElementById(`keys-list-${userId}`);
        const keysCount = document.getElementById(`keys-count-${userId}`);

        keysCount.textContent = `${keys.length} key${keys.length !== 1 ? 's' : ''}`;

        if (keys.length === 0) {
            keysList.innerHTML = '<div class="no-keys">No API keys. Click "+ Add Key" to create one.</div>';
            return;
        }

        keysList.innerHTML = keys.map(key => `
      <div class="api-key-item" data-key-id="${key.id}">
        <div class="api-key-info">
          <div class="api-key-name">${escapeHtml(key.name || 'Unnamed Key')}</div>
          <div class="api-key-meta">
            <span class="api-key-created">Created ${formatDate(key.created_at)}</span>
            ${key.permissions.map(p => `<span class="permission-badge">${p}</span>`).join('')}
          </div>
        </div>
        <div class="api-key-actions">
          <button class="revoke-btn" data-action="revoke" data-key-id="${key.id}" data-key-name="${escapeHtml(key.name || 'this key')}" data-user-id="${userId}">Revoke</button>
        </div>
      </div>
    `).join('');
    };

    // Edit user
    const editUser = (userId) => {
        const user = users.find(u => u.id === userId);
        if (!user) return;

        userModalTitle.textContent = 'Edit User';
        userIdInput.value = user.id;
        userNameInput.value = user.name;
        userEmailInput.value = user.email;
        userOrgSearchInput.value = user.organization?.name || user.org_id;
        userOrgIdInput.value = user.org_id;
        userOrgSearchInput.classList.add('has-value');

        if (user.team) {
            userTeamSearchInput.value = user.team.name;
            userTeamInput.value = user.team.id;
            userTeamSearchInput.classList.add('has-value');
        } else {
            userTeamSearchInput.value = '';
            userTeamInput.value = '';
            userTeamSearchInput.classList.remove('has-value');
        }

        userModal.classList.add('visible');
    };

    // Confirm delete user
    const confirmDeleteUser = (userId, userName) => {
        confirmTitle.textContent = 'Delete User';
        confirmMessage.textContent = `Are you sure you want to delete "${userName}"? This will also revoke all their API keys.`;
        pendingDeleteAction = async () => {
            try {
                const result = await window.electron.deleteUser(userId);
                if (result.success) {
                    users = users.filter(u => u.id !== userId);
                    delete apiKeysByUser[userId];
                    renderUsers();
                    showStatus('User deleted successfully');
                } else {
                    showStatus(result.error || 'Failed to delete user', 'error');
                }
            } catch (err) {
                showStatus(`Error: ${err.message}`, 'error');
            }
        };
        confirmModal.classList.add('visible');
    };

    // Open create API key modal
    const openCreateApiKeyModal = (userId, orgId) => {
        apikeyUserIdInput.value = userId;
        apikeyOrgIdInput.value = orgId;
        apikeyNameInput.value = '';
        apikeyRateLimitInput.value = '100';
        document.getElementById('perm-manage-sessions').checked = true;
        document.getElementById('perm-manage-context').checked = false;
        document.getElementById('perm-manage-users').checked = false;
        apikeyModal.classList.add('visible');
    };

    // Confirm revoke API key
    const confirmRevokeApiKey = (keyId, keyName, userId) => {
        confirmTitle.textContent = 'Revoke API Key';
        confirmMessage.textContent = `Are you sure you want to revoke "${keyName}"? This action cannot be undone.`;
        pendingDeleteAction = async () => {
            try {
                const result = await window.electron.deleteApiKey(keyId);
                if (result.success) {
                    apiKeysByUser[userId] = apiKeysByUser[userId].filter(k => k.id !== keyId);
                    renderApiKeys(userId, apiKeysByUser[userId]);
                    showStatus('API key revoked successfully');
                } else {
                    showStatus(result.error || 'Failed to revoke API key', 'error');
                }
            } catch (err) {
                showStatus(`Error: ${err.message}`, 'error');
            }
        };
        confirmModal.classList.add('visible');
    };

    // Modal close handlers
    document.querySelectorAll('[data-close-modal]').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.modal.visible').forEach(modal => {
                modal.classList.remove('visible');
            });
        });
    });

    // Close modal when clicking outside
    document.querySelectorAll('.modal').forEach(modal => {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.classList.remove('visible');
            }
        });
    });

    // Organization dropdown handlers
    const renderOrgDropdown = () => {
        orgDropdown.innerHTML = '';
        if (filteredOrgs.length === 0) {
            const noResults = document.createElement('div');
            noResults.className = 'dropdown-item no-results';
            noResults.textContent = 'No organizations found';
            orgDropdown.appendChild(noResults);
        } else {
            filteredOrgs.forEach((org, index) => {
                const item = document.createElement('div');
                item.className = 'dropdown-item';
                if (index === highlightedOrgIndex) {
                    item.classList.add('highlighted');
                }
                item.textContent = org.name;
                item.addEventListener('click', () => selectOrg(org));
                orgDropdown.appendChild(item);
            });
        }
    };

    const selectOrg = (org) => {
        userOrgSearchInput.value = org.name;
        userOrgIdInput.value = org.id;
        userOrgSearchInput.classList.add('has-value');
        orgDropdown.classList.remove('visible');

        // Clear team selection when organization changes
        userTeamSearchInput.value = '';
        userTeamInput.value = '';
        userTeamSearchInput.classList.remove('has-value');
    };

    userOrgSearchInput.addEventListener('input', () => {
        userOrgIdInput.value = '';
        userOrgSearchInput.classList.remove('has-value');
        const query = userOrgSearchInput.value.toLowerCase();
        filteredOrgs = organizations.filter(org =>
            org.name.toLowerCase().includes(query)
        );
        highlightedOrgIndex = filteredOrgs.length > 0 ? 0 : -1;
        renderOrgDropdown();
        orgDropdown.classList.add('visible');
    });

    userOrgSearchInput.addEventListener('focus', () => {
        filteredOrgs = [...organizations];
        highlightedOrgIndex = -1;
        renderOrgDropdown();
        orgDropdown.classList.add('visible');
    });

    userOrgSearchInput.addEventListener('keydown', (e) => {
        switch (e.key) {
            case 'ArrowDown':
                e.preventDefault();
                if (highlightedOrgIndex < filteredOrgs.length - 1) {
                    highlightedOrgIndex++;
                    renderOrgDropdown();
                }
                break;
            case 'ArrowUp':
                e.preventDefault();
                if (highlightedOrgIndex > 0) {
                    highlightedOrgIndex--;
                    renderOrgDropdown();
                }
                break;
            case 'Enter':
                e.preventDefault();
                if (highlightedOrgIndex >= 0 && highlightedOrgIndex < filteredOrgs.length) {
                    selectOrg(filteredOrgs[highlightedOrgIndex]);
                }
                break;
            case 'Escape':
                orgDropdown.classList.remove('visible');
                break;
        }
    });

    document.addEventListener('click', (e) => {
        if (!e.target.closest('.searchable-select')) {
            orgDropdown.classList.remove('visible');
            teamDropdown.classList.remove('visible');
        }
    });

    // Team dropdown handlers
    const renderTeamDropdown = () => {
        teamDropdown.innerHTML = '';
        if (!userOrgIdInput.value) {
            const noOrg = document.createElement('div');
            noOrg.className = 'dropdown-item no-results';
            noOrg.textContent = 'Select an organization first';
            teamDropdown.appendChild(noOrg);
        } else if (filteredTeams.length === 0) {
            const noResults = document.createElement('div');
            noResults.className = 'dropdown-item no-results';
            noResults.textContent = 'No teams found';
            teamDropdown.appendChild(noResults);
        } else {
            console.log(filteredTeams)
            filteredTeams.forEach((team, index) => {
                const item = document.createElement('div');
                item.className = 'dropdown-item';
                if (index === highlightedTeamIndex) {
                    item.classList.add('highlighted');
                }
                item.textContent = team.name;
                item.addEventListener('click', () => selectTeam(team));
                teamDropdown.appendChild(item);
            });
        }
    };

    const selectTeam = (team) => {
        userTeamSearchInput.value = team.name;
        userTeamInput.value = team.id;
        userTeamSearchInput.classList.add('has-value');
        teamDropdown.classList.remove('visible');
    };

    userTeamSearchInput.addEventListener('input', () => {
        userTeamInput.value = '';
        userTeamSearchInput.classList.remove('has-value');

        if (!userOrgIdInput.value) {
            filteredTeams = [];
        } else {
            const query = userTeamSearchInput.value.toLowerCase();
            const allTeams = getTeamsForOrg(userOrgIdInput.value);
            filteredTeams = allTeams.filter(team =>
            ({
                name: team.name,
                id: team.id
            })
            );
        }

        highlightedTeamIndex = filteredTeams.length > 0 ? 0 : -1;
        renderTeamDropdown();
        teamDropdown.classList.add('visible');
    });

    userTeamSearchInput.addEventListener('focus', () => {
        if (!userOrgIdInput.value) {
            filteredTeams = [];
        } else {
            filteredTeams = getTeamsForOrg(userOrgIdInput.value);
        }
        highlightedTeamIndex = -1;
        renderTeamDropdown();
        teamDropdown.classList.add('visible');
    });

    userTeamSearchInput.addEventListener('keydown', (e) => {
        switch (e.key) {
            case 'ArrowDown':
                e.preventDefault();
                if (highlightedTeamIndex < filteredTeams.length - 1) {
                    highlightedTeamIndex++;
                    renderTeamDropdown();
                }
                break;
            case 'ArrowUp':
                e.preventDefault();
                if (highlightedTeamIndex > 0) {
                    highlightedTeamIndex--;
                    renderTeamDropdown();
                }
                break;
            case 'Enter':
                e.preventDefault();
                if (highlightedTeamIndex >= 0 && highlightedTeamIndex < filteredTeams.length) {
                    selectTeam(filteredTeams[highlightedTeamIndex]);
                }
                break;
            case 'Escape':
                teamDropdown.classList.remove('visible');
                break;
        }
    });

    // Save user
    saveUserBtn.addEventListener('click', async () => {
        const userId = userIdInput.value;
        const name = userNameInput.value.trim();
        const email = userEmailInput.value.trim();
        const orgId = userOrgIdInput.value.trim();
        const teamId = userTeamInput.value.trim() || null;

        if (!name || !email || !orgId) {
            showStatus('Please fill in all required fields', 'error');
            return;
        }

        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(email)) {
            showStatus('Please enter a valid email address', 'error');
            return;
        }

        saveUserBtn.disabled = true;

        try {
            let result;
            if (userId) {
                // Update existing user
                result = await window.electron.updateUser(userId, { name, email, org_id: orgId, team_id: teamId });
            } else {
                // Create new user
                result = await window.electron.createUserOnly({ name, email, org_id: orgId, team_id: teamId });
            }

            if (result.success) {
                userModal.classList.remove('visible');
                await loadUsers();
                showStatus(userId ? 'User updated successfully' : 'User created successfully');
            } else {
                showStatus(result.error || 'Failed to save user', 'error');
            }
        } catch (err) {
            showStatus(`Error: ${err.message}`, 'error');
        } finally {
            saveUserBtn.disabled = false;
        }
    });

    // Create API key
    createApikeyBtn.addEventListener('click', async () => {
        const userId = apikeyUserIdInput.value;
        const orgId = apikeyOrgIdInput.value;
        const name = apikeyNameInput.value.trim() || null;
        const rateLimit = parseInt(apikeyRateLimitInput.value, 10) || 100;

        const permissions = [];
        if (document.getElementById('perm-manage-sessions').checked) {
            permissions.push('manage_sessions');
        }
        if (document.getElementById('perm-manage-context').checked) {
            permissions.push('manage_context');
        }
        if (document.getElementById('perm-manage-users').checked) {
            permissions.push('manage_users');
        }

        if (permissions.length === 0) {
            showStatus('Please select at least one permission', 'error');
            return;
        }

        createApikeyBtn.disabled = true;

        try {
            const result = await window.electron.createApiKey({
                user_id: userId,
                org_id: orgId,
                name,
                permissions,
                rate_limit: rateLimit
            });

            if (result.success) {
                apikeyModal.classList.remove('visible');

                // Refresh the API keys list
                const keys = await loadApiKeysForUser(userId);
                renderApiKeys(userId, keys);

                // Show the created API key
                createdApiKeyEl.textContent = result.apiKey;
                apikeyCreatedModal.classList.add('visible');
            } else {
                showStatus(result.error || 'Failed to create API key', 'error');
            }
        } catch (err) {
            showStatus(`Error: ${err.message}`, 'error');
        } finally {
            createApikeyBtn.disabled = false;
        }
    });

    // Copy API key
    copyApikeyBtn.addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(createdApiKeyEl.textContent);
            copyApikeyBtn.textContent = 'Copied!';
            setTimeout(() => {
                copyApikeyBtn.textContent = 'Copy';
            }, 2000);
        } catch (err) {
            showStatus('Failed to copy to clipboard', 'error');
        }
    });

    // Confirm delete action
    confirmDeleteBtn.addEventListener('click', async () => {
        confirmModal.classList.remove('visible');
        if (pendingDeleteAction) {
            await pendingDeleteAction();
            pendingDeleteAction = null;
        }
    });

    // Add user button
    addUserBtn.addEventListener('click', () => {
        userModalTitle.textContent = 'Add User';
        userIdInput.value = '';
        userNameInput.value = '';
        userEmailInput.value = '';
        userOrgSearchInput.value = '';
        userOrgIdInput.value = '';
        userOrgSearchInput.classList.remove('has-value');
        userTeamSearchInput.value = '';
        userTeamInput.value = '';
        userTeamSearchInput.classList.remove('has-value');
        userModal.classList.add('visible');
    });

    // Back button
    backBtn.addEventListener('click', () => {
        window.electron.closeUsersWindow();
    });

    // Event delegation for dynamically created buttons
    usersList.addEventListener('click', async (e) => {
        const target = e.target.closest('[data-action]');
        if (!target) return;

        const action = target.dataset.action;
        const userId = target.dataset.userId;

        switch (action) {
            case 'toggle':
                await toggleUserDetails(userId);
                break;
            case 'edit':
                e.stopPropagation();
                editUser(userId);
                break;
            case 'delete':
                e.stopPropagation();
                confirmDeleteUser(userId, target.dataset.userName);
                break;
            case 'add-key':
                openCreateApiKeyModal(userId, target.dataset.orgId);
                break;
            case 'revoke':
                confirmRevokeApiKey(target.dataset.keyId, target.dataset.keyName, userId);
                break;
        }
    });

    // Search
    searchInput.addEventListener('input', () => {
        renderUsers();
    });

    // Initial load
    await loadOrganizations();
    await loadUsers();
});

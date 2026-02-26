const { registerConfigHandlers } = require('./config');
const { registerOrganizationsHandlers } = require('./organizations');
const { registerUsersHandlers } = require('./users');
const { registerSessionsHandlers } = require('./sessions');

const registerAllHandlers = () => {
  registerConfigHandlers();
  registerOrganizationsHandlers();
  registerUsersHandlers();
  registerSessionsHandlers();
};

module.exports = { registerAllHandlers };

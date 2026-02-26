ALTER TABLE positions
  ADD COLUMN organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
  ADD COLUMN team_id UUID REFERENCES teams(id) ON DELETE CASCADE,
  ADD COLUMN created_by UUID REFERENCES users(id) ON DELETE SET NULL;

CREATE INDEX idx_positions_organization_id ON positions(organization_id);
CREATE INDEX idx_positions_team_id ON positions(team_id);
CREATE INDEX idx_positions_created_by ON positions(created_by);
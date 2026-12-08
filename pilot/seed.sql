-- Only fictional, non-authenticated local actors. Never import production grants.
INSERT OR IGNORE INTO principals VALUES ('principal:demo-operator','user',1);
INSERT OR IGNORE INTO principals VALUES ('principal:demo-agent','agent',1);
INSERT OR IGNORE INTO principals VALUES ('principal:mock-sensor','service',1);
INSERT OR IGNORE INTO domains VALUES ('domain:demo','principal:demo-operator',1,1,1);
INSERT OR IGNORE INTO memberships VALUES ('domain:demo','principal:demo-operator',1);
INSERT OR IGNORE INTO memberships VALUES ('domain:demo','principal:demo-agent',1);
INSERT OR IGNORE INTO memberships VALUES ('domain:demo','principal:mock-sensor',1);
INSERT OR IGNORE INTO capabilities VALUES ('cap:mock-temperature','domain:demo','principal:mock-sensor','1.0.0',1);
INSERT OR IGNORE INTO tasks VALUES ('task:demo','domain:demo','principal:demo-operator');

-- == == == == == == == == == == == == == == == == == == == == == == == == == == == == == ==
-- Campus
Trash
Management
System — MySQL
8.4
Schema
-- Python
3.14
Compatible
-- == == == == == == == == == == == == == == == == == == == == == == == == == == == == == ==

CREATE
DATABASE
IF
NOT
EXISTS
trash_mgmt
CHARACTER
SET
utf8mb4
COLLATE
utf8mb4_unicode_ci;
USE
trash_mgmt;

-- ─── Cameras ───────────────────────────────────────────────
CREATE
TABLE
cameras(
    id
INT
AUTO_INCREMENT
PRIMARY
KEY,
cam_code
VARCHAR(20)
NOT
NULL
UNIQUE, -- e.g.CAM - 01
location_name
VARCHAR(100)
NOT
NULL,
description
TEXT,
ip_address
VARCHAR(45),
latitude
DECIMAL(10, 7),
longitude
DECIMAL(10, 7),
fps
TINYINT
UNSIGNED
DEFAULT
30,
resolution
VARCHAR(20)
DEFAULT
'1920x1080',
status
ENUM('online', 'offline', 'maintenance')
DEFAULT
'offline',
last_ping
DATETIME,
installed_at
DATETIME
DEFAULT
CURRENT_TIMESTAMP,
updated_at
DATETIME
DEFAULT
CURRENT_TIMESTAMP
ON
UPDATE
CURRENT_TIMESTAMP
) ENGINE = InnoDB;

-- ─── Detection
Events ──────────────────────────────────────
CREATE
TABLE
detection_events(
    id
BIGINT
AUTO_INCREMENT
PRIMARY
KEY,
camera_id
INT
NOT
NULL,
event_type
ENUM('trash', 'littering', 'bin_overflow', 'illegal_dumping')
NOT
NULL,
confidence
DECIMAL(5, 4)
NOT
NULL, -- 0.0000 – 1.0000
label
VARCHAR(100), -- e.g.
"plastic_bag", "bottle"
bbox_x
FLOAT, -- bounding
box
top - left
x(0 - 1
normalised)
bbox_y
FLOAT,
bbox_w
FLOAT,
bbox_h
FLOAT,
frame_path
VARCHAR(500), -- saved
snapshot
path
raw_json
JSON, -- full
YOLO
output
payload
severity
ENUM('low', 'medium', 'high', 'critical')
DEFAULT
'low',
detected_at
DATETIME(3)
DEFAULT
CURRENT_TIMESTAMP(3),
FOREIGN
KEY(camera_id)
REFERENCES
cameras(id)
ON
DELETE
CASCADE,
INDEX
idx_camera_time(camera_id, detected_at),
INDEX
idx_detected_at(detected_at),
INDEX
idx_severity(severity)
) ENGINE = InnoDB;

-- ─── Alerts ────────────────────────────────────────────────
CREATE
TABLE
alerts(
    id
BIGINT
AUTO_INCREMENT
PRIMARY
KEY,
event_id
BIGINT
NOT
NULL,
camera_id
INT
NOT
NULL,
alert_type
ENUM('email', 'sms', 'dashboard', 'webhook')
DEFAULT
'dashboard',
status
ENUM('pending', 'sent', 'acknowledged', 'resolved')
DEFAULT
'pending',
message
TEXT,
acknowledged_by
VARCHAR(100),
acknowledged_at
DATETIME,
created_at
DATETIME
DEFAULT
CURRENT_TIMESTAMP,
resolved_at
DATETIME,
FOREIGN
KEY(event_id)
REFERENCES
detection_events(id)
ON
DELETE
CASCADE,
FOREIGN
KEY(camera_id)
REFERENCES
cameras(id)
ON
DELETE
CASCADE,
INDEX
idx_status(status),
INDEX
idx_created(created_at)
) ENGINE = InnoDB;

-- ─── Users(admin / staff) ─────────────────────────────────
CREATE
TABLE
users(
    id
INT
AUTO_INCREMENT
PRIMARY
KEY,
username
VARCHAR(50)
NOT
NULL
UNIQUE,
email
VARCHAR(150)
NOT
NULL
UNIQUE,
password_hash
VARCHAR(256)
NOT
NULL,
role
ENUM('superadmin', 'admin', 'staff', 'viewer')
DEFAULT
'viewer',
full_name
VARCHAR(100),
is_active
BOOLEAN
DEFAULT
TRUE,
created_at
DATETIME
DEFAULT
CURRENT_TIMESTAMP,
last_login
DATETIME
) ENGINE = InnoDB;

-- ─── Cleanliness
Scores(daily
rollup) ─────────────────────
CREATE
TABLE
cleanliness_scores(
    id
BIGINT
AUTO_INCREMENT
PRIMARY
KEY,
camera_id
INT
NOT
NULL,
score_date
DATE
NOT
NULL,
score
DECIMAL(5, 2)
NOT
NULL, -- 0.00 – 100.00
total_events
INT
DEFAULT
0,
high_severity
INT
DEFAULT
0,
med_severity
INT
DEFAULT
0,
low_severity
INT
DEFAULT
0,
notes
TEXT,
computed_at
DATETIME
DEFAULT
CURRENT_TIMESTAMP,
UNIQUE
KEY
uq_cam_date(camera_id, score_date),
FOREIGN
KEY(camera_id)
REFERENCES
cameras(id)
ON
DELETE
CASCADE
) ENGINE = InnoDB;

-- ─── System
Logs ───────────────────────────────────────────
CREATE
TABLE
system_logs(
    id
BIGINT
AUTO_INCREMENT
PRIMARY
KEY,
level
ENUM('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')
DEFAULT
'INFO',
source
VARCHAR(100), -- e.g.
"api_server", "cam_agent_01"
message
TEXT
NOT
NULL,
extra
JSON,
logged_at
DATETIME(3)
DEFAULT
CURRENT_TIMESTAMP(3),
INDEX
idx_level(level),
INDEX
idx_source(source),
INDEX
idx_time(logged_at)
) ENGINE = InnoDB;

-- ─── Notification
Config ───────────────────────────────────
CREATE
TABLE
notification_config(
    id
INT
AUTO_INCREMENT
PRIMARY
KEY,
channel
ENUM('email', 'sms', 'webhook')
NOT
NULL,
target
VARCHAR(300)
NOT
NULL, -- email / phone / url
min_severity
ENUM('low', 'medium', 'high', 'critical')
DEFAULT
'high',
is_active
BOOLEAN
DEFAULT
TRUE,
created_at
DATETIME
DEFAULT
CURRENT_TIMESTAMP
) ENGINE = InnoDB;

-- ─── Seed
Data ─────────────────────────────────────────────
INSERT
INTO
cameras(cam_code, location_name, description, ip_address, fps, status)
VALUES
('CAM-01', 'Main Gate', 'Primary entrance gate camera', '192.168.1.101', 30, 'online'),
('CAM-02', 'Library', 'Library entrance and surroundings', '192.168.1.102', 30, 'online'),
('CAM-03', 'Cafeteria', 'Outdoor dining and bin area', '192.168.1.103', 30, 'online'),
('CAM-04', 'Parking Lot', 'North parking lot perimeter', '192.168.1.104', 30, 'online'),
('CAM-05', 'Sports Field', 'Athletics field and bleachers', '192.168.1.105', 24, 'online'),
('CAM-06', 'Dormitory', 'Dormitory block A exterior', '192.168.1.106', 30, 'online'),
('CAM-07', 'Admin Block', 'Administrative building entrance', '192.168.1.107', 30, 'online'),
('CAM-08', 'Science Lab', 'Science block exterior walkway', '192.168.1.108', 30, 'online'),
('CAM-09', 'Canteen', 'Canteen outdoor seating', '192.168.1.109', 30, 'online'),
('CAM-10', 'Basketball', 'Basketball court and surroundings', '192.168.1.110', 30, 'online'),
('CAM-11', 'Garden', 'Campus botanical garden path', '192.168.1.111', 30, 'online'),
('CAM-12', 'Bus Stop', 'Campus bus stop and shelter', '192.168.1.112', 30, 'online');

INSERT
INTO
users(username, email, password_hash, role, full_name)
VALUES
('admin', 'admin@campus.edu',
 '$2b$12$placeholder_hash_replace_with_real_bcrypt',
 'superadmin', 'System Administrator');

INSERT
INTO
notification_config(channel, target, min_severity)
VALUES
('email', 'facilities@campus.edu', 'high'),
('email', 'security@campus.edu', 'critical'),
('webhook', 'http://localhost:8000/internal/webhook', 'medium');
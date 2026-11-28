CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE allocation_groups (
	id VARCHAR(36) NOT NULL, 
	order_id VARCHAR(36) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	snapshot JSONB NOT NULL, 
	PRIMARY KEY (id)
)

;
CREATE INDEX ix_allocation_groups_order_id ON allocation_groups (order_id);

CREATE TABLE equipment_operations (
	id VARCHAR(120) NOT NULL, 
	fingerprint VARCHAR(64) NOT NULL, 
	result JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
)

;

CREATE TABLE equipment_types (
	id VARCHAR(36) NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	description TEXT NOT NULL, 
	image_url TEXT NOT NULL, 
	daily_rate BIGINT NOT NULL, 
	damaged_rate BIGINT NOT NULL, 
	lost_rate BIGINT NOT NULL, 
	active BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (daily_rate > 0 AND damaged_rate >= 0 AND lost_rate >= 0), 
	UNIQUE (name)
)

;

CREATE TABLE equipment_units (
	id VARCHAR(36) NOT NULL, 
	type_id VARCHAR(36) NOT NULL, 
	code VARCHAR(40) NOT NULL, 
	condition VARCHAR(20) NOT NULL, 
	active BOOLEAN NOT NULL, 
	custody_order VARCHAR(36), 
	PRIMARY KEY (id), 
	CHECK (condition IN ('NORMAL','DAMAGED','LOST','MAINTENANCE')), 
	FOREIGN KEY(type_id) REFERENCES equipment_types (id), 
	UNIQUE (code)
)

;
CREATE INDEX ix_equipment_units_type_id ON equipment_units (type_id);

CREATE TABLE equipment_condition_history (
	id VARCHAR(36) NOT NULL, 
	unit_id VARCHAR(36) NOT NULL, 
	actor VARCHAR(100) NOT NULL, 
	action VARCHAR(40) NOT NULL, 
	detail JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(unit_id) REFERENCES equipment_units (id)
)

;
CREATE INDEX ix_equipment_condition_history_unit_id ON equipment_condition_history (unit_id);

CREATE TABLE reservations (
	id VARCHAR(36) NOT NULL, 
	group_id VARCHAR(36) NOT NULL, 
	unit_id VARCHAR(36) NOT NULL, 
	start_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	end_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	active BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (end_at > start_at), 
	CONSTRAINT no_unit_overlap EXCLUDE USING gist (unit_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (active), 
	FOREIGN KEY(group_id) REFERENCES allocation_groups (id), 
	FOREIGN KEY(unit_id) REFERENCES equipment_units (id)
)

;
CREATE INDEX ix_reservations_group_id ON reservations (group_id);
CREATE INDEX ix_reservations_unit_id ON reservations (unit_id);
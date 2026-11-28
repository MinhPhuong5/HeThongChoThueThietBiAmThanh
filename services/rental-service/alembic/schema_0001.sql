
CREATE TABLE outbox_events (
	id VARCHAR(100) NOT NULL, 
	payload JSONB NOT NULL, 
	state VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
)

;
CREATE INDEX ix_outbox_events_state ON outbox_events (state);

CREATE TABLE users (
	id VARCHAR(36) NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	password_hash TEXT NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (role IN ('CUSTOMER','ADMIN')), 
	UNIQUE (email)
)

;

CREATE TABLE receipts (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	payment_id VARCHAR(100) NOT NULL, 
	snapshot JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (payment_id)
)

;
CREATE INDEX ix_receipts_user_id ON receipts (user_id);

CREATE TABLE rental_orders (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	start_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	end_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	total BIGINT NOT NULL, 
	daily_total BIGINT NOT NULL, 
	group_id VARCHAR(100), 
	payment_id VARCHAR(100), 
	payment_url TEXT, 
	refund_status VARCHAR(30), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (end_at > start_at), 
	CHECK (total >= 0 AND daily_total >= 0), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;
CREATE INDEX ix_rental_orders_status ON rental_orders (status);
CREATE INDEX ix_rental_orders_user_id ON rental_orders (user_id);

CREATE TABLE saga_operations (
	id VARCHAR(100) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	order_id VARCHAR(36), 
	kind VARCHAR(30) NOT NULL, 
	state VARCHAR(30) NOT NULL, 
	step VARCHAR(30) NOT NULL, 
	fingerprint VARCHAR(64) NOT NULL, 
	payload JSONB NOT NULL, 
	result JSONB NOT NULL, 
	attempts INTEGER NOT NULL, 
	next_attempt TIMESTAMP WITH TIME ZONE NOT NULL, 
	error VARCHAR(200), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;
CREATE INDEX ix_saga_operations_next_attempt ON saga_operations (next_attempt);
CREATE INDEX ix_saga_operations_order_id ON saga_operations (order_id);
CREATE INDEX ix_saga_operations_state ON saga_operations (state);
CREATE INDEX ix_saga_operations_user_id ON saga_operations (user_id);

CREATE TABLE compensation_evidence (
	id VARCHAR(36) NOT NULL, 
	order_id VARCHAR(36) NOT NULL, 
	unit_id VARCHAR(36) NOT NULL, 
	actor VARCHAR(36) NOT NULL, 
	filename VARCHAR(100) NOT NULL, 
	mime VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES rental_orders (id), 
	FOREIGN KEY(actor) REFERENCES users (id)
)

;
CREATE INDEX ix_compensation_evidence_order_id ON compensation_evidence (order_id);

CREATE TABLE financial_obligations (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	order_id VARCHAR(36) NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	amount BIGINT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	batch_id VARCHAR(36), 
	detail JSONB NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (amount > 0), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(order_id) REFERENCES rental_orders (id)
)

;
CREATE INDEX ix_financial_obligations_batch_id ON financial_obligations (batch_id);
CREATE INDEX ix_financial_obligations_order_id ON financial_obligations (order_id);
CREATE INDEX ix_financial_obligations_user_id ON financial_obligations (user_id);

CREATE TABLE rental_extensions (
	id VARCHAR(36) NOT NULL, 
	order_id VARCHAR(36) NOT NULL, 
	old_end TIMESTAMP WITH TIME ZONE NOT NULL, 
	new_end TIMESTAMP WITH TIME ZONE NOT NULL, 
	amount BIGINT NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	payment_id VARCHAR(100), 
	payment_url TEXT, 
	group_id VARCHAR(100), 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES rental_orders (id)
)

;
CREATE INDEX ix_rental_extensions_order_id ON rental_extensions (order_id);

CREATE TABLE rental_items (
	id VARCHAR(36) NOT NULL, 
	order_id VARCHAR(36) NOT NULL, 
	type_id VARCHAR(36) NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	quantity INTEGER NOT NULL, 
	daily_rate BIGINT NOT NULL, 
	allocations JSONB NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id, type_id), 
	CHECK (quantity > 0 AND daily_rate > 0), 
	FOREIGN KEY(order_id) REFERENCES rental_orders (id)
)

;
CREATE INDEX ix_rental_items_order_id ON rental_items (order_id);

CREATE TABLE workflow_records (
	id VARCHAR(36) NOT NULL, 
	order_id VARCHAR(36) NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	actor VARCHAR(36) NOT NULL, 
	detail JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES rental_orders (id), 
	FOREIGN KEY(actor) REFERENCES users (id)
)

;
CREATE INDEX ix_workflow_records_order_id ON workflow_records (order_id);
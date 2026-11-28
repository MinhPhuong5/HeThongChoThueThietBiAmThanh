
CREATE TABLE payments (
	id VARCHAR(100) NOT NULL, 
	reference VARCHAR(100) NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	amount BIGINT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	fingerprint VARCHAR(64) NOT NULL, 
	url TEXT NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (amount > 0), 
	UNIQUE (reference)
)

;
CREATE INDEX ix_payments_status ON payments (status);
CREATE INDEX ix_payments_user_id ON payments (user_id);

CREATE TABLE gateway_events (
	id VARCHAR(64) NOT NULL, 
	payment_id VARCHAR(100) NOT NULL, 
	payload JSONB NOT NULL, 
	delivered BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(payment_id) REFERENCES payments (id)
)

;
CREATE INDEX ix_gateway_events_delivered ON gateway_events (delivered);
CREATE INDEX ix_gateway_events_payment_id ON gateway_events (payment_id);

CREATE TABLE gateway_transactions (
	id VARCHAR(100) NOT NULL, 
	payment_id VARCHAR(100) NOT NULL, 
	amount BIGINT NOT NULL, 
	pay_date VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(payment_id) REFERENCES payments (id)
)

;
CREATE INDEX ix_gateway_transactions_payment_id ON gateway_transactions (payment_id);

CREATE TABLE refunds (
	id VARCHAR(100) NOT NULL, 
	payment_id VARCHAR(100) NOT NULL, 
	transaction_id VARCHAR(100) NOT NULL, 
	amount BIGINT NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	gateway_request_id VARCHAR(40) NOT NULL, 
	detail JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (amount > 0), 
	FOREIGN KEY(payment_id) REFERENCES payments (id), 
	FOREIGN KEY(transaction_id) REFERENCES gateway_transactions (id), 
	UNIQUE (gateway_request_id)
)

;
CREATE INDEX ix_refunds_payment_id ON refunds (payment_id);
CREATE INDEX ix_refunds_status ON refunds (status);
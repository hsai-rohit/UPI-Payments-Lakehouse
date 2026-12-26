-- Source tables, as the payment app would hold them.
--
-- customer_id, payment_id and so on are deliberately NOT unique, and there are no
-- foreign keys. The generator adds duplicates and bad records on purpose, so that
-- the pipeline has something real to clean. row_id tells two copies apart.
--
-- updated_at says when a row last changed. A later copy job can use it to pick up
-- only new and changed rows.

DROP TABLE IF EXISTS complaints, payments, merchants, customers;

CREATE TABLE customers (
    row_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  text NOT NULL,
    full_name    text,
    email        text,
    upi_id       text,
    bank_name    text,
    city         text,
    state        text,
    created_at   timestamptz NOT NULL,
    updated_at   timestamptz NOT NULL
);

CREATE TABLE merchants (
    row_id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    merchant_id    text NOT NULL,
    merchant_name  text,
    category       text,
    upi_id         text,
    city           text,
    state          text,
    created_at     timestamptz NOT NULL,
    updated_at     timestamptz NOT NULL
);

CREATE TABLE payments (
    row_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id      text NOT NULL,
    customer_id     text,
    merchant_id     text,
    amount          numeric(12, 2),   -- rupees; numeric is exact, float is not
    status          text,             -- SUCCESS, FAILED or PENDING
    failure_reason  text,             -- filled only when status is FAILED
    initiated_at    timestamptz,
    completed_at    timestamptz,      -- empty while the payment is PENDING
    updated_at      timestamptz NOT NULL
);

CREATE TABLE complaints (
    row_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    complaint_id    text NOT NULL,
    payment_id      text,
    customer_id     text,
    channel         text,             -- APP, EMAIL or PHONE
    complaint_text  text,
    status          text,             -- OPEN or RESOLVED
    created_at      timestamptz NOT NULL,
    resolved_at     timestamptz,
    updated_at      timestamptz NOT NULL
);

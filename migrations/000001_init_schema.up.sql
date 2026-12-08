BEGIN;

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (email <> '' AND email = lower(btrim(email))),
    CHECK (btrim(full_name) <> '' AND btrim(password_hash) <> ''),
    CHECK (role IN ('user', 'restaurant', 'courier', 'admin'))
);

CREATE TABLE restaurants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id UUID NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (btrim(name) <> '' AND btrim(address) <> '')
);

CREATE INDEX restaurants_owner_id_idx ON restaurants (owner_id);

CREATE TABLE menu_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    restaurant_id UUID NOT NULL REFERENCES restaurants (id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    description TEXT,
    price NUMERIC(12,2) NOT NULL,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (restaurant_id, name),
    CHECK (name = btrim(name) AND name <> ''),
    CHECK (price > 0 AND price <> 'NaN'::numeric),
    CHECK (description IS NULL OR btrim(description) <> ''),
    CHECK (NOT is_available OR description IS NOT NULL)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    restaurant_id UUID NOT NULL REFERENCES restaurants (id) ON DELETE RESTRICT,
    courier_id UUID REFERENCES users (id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'PENDING',
    delivery_address TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (status IN ('PENDING', 'CONFIRMED', 'PREPARING', 'READY', 'DELIVERING', 'DELIVERED', 'CANCELLED')),
    CHECK (btrim(delivery_address) <> ''),
    CHECK (status NOT IN ('DELIVERING', 'DELIVERED') OR courier_id IS NOT NULL)
);

CREATE INDEX orders_customer_id_idx ON orders (customer_id);
CREATE INDEX orders_restaurant_id_idx ON orders (restaurant_id);
CREATE INDEX orders_courier_id_idx ON orders (courier_id);
CREATE INDEX orders_status_idx ON orders (status);

CREATE TABLE order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
    menu_item_id UUID NOT NULL REFERENCES menu_items (id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    UNIQUE (order_id, menu_item_id),
    CHECK (quantity > 0),
    CHECK (unit_price > 0 AND unit_price <> 'NaN'::numeric)
);

CREATE INDEX order_items_menu_item_id_idx ON order_items (menu_item_id);

CREATE TABLE order_status_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
    changed_by UUID NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    old_status TEXT,
    new_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (old_status IN ('PENDING', 'CONFIRMED', 'PREPARING', 'READY', 'DELIVERING', 'DELIVERED', 'CANCELLED')),
    CHECK (new_status IN ('PENDING', 'CONFIRMED', 'PREPARING', 'READY', 'DELIVERING', 'DELIVERED', 'CANCELLED')),
    CHECK ((old_status IS NULL) = (new_status = 'PENDING')),
    CHECK (old_status IS NULL OR old_status <> new_status)
);

CREATE INDEX order_status_history_order_id_idx ON order_status_history (order_id, created_at, id);
CREATE INDEX order_status_history_changed_by_idx ON order_status_history (changed_by);
CREATE UNIQUE INDEX order_status_history_initial_idx ON order_status_history (order_id) WHERE old_status IS NULL;

COMMIT;

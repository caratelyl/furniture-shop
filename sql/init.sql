-- Мебельный магазин. Скрипт развёртывания PostgreSQL.
-- Сначала создайте базу (эту команду выполняют вне транзакции, из postgres):
--   CREATE DATABASE furniture_shop;
-- Затем:
--   psql -d furniture_shop -f sql/init.sql
--
-- Приложение само создаёт такие же таблицы командами
--   python manage.py migrate
--   python manage.py seed
-- Не выполняйте этот скрипт поверх уже применённых миграций Django:
-- имена таблиц совпадут и вторая установка завершится ошибкой.

CREATE SCHEMA IF NOT EXISTS shop;
SET search_path TO shop;

DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS product_categories CASCADE;
DROP TABLE IF EXISTS accounts CASCADE;
DROP TABLE IF EXISTS order_statuses CASCADE;

CREATE TABLE product_categories (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name varchar(100) NOT NULL UNIQUE
);

CREATE TABLE products (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id uuid NOT NULL REFERENCES product_categories (id) ON DELETE RESTRICT,
    name varchar(200) NOT NULL,
    description text NULL,
    price numeric(12, 2) NOT NULL CHECK (price >= 0),
    stock_quantity integer NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    is_available boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE order_statuses (
    code varchar(32) PRIMARY KEY,
    title varchar(100) NOT NULL UNIQUE,
    sort_order smallint NOT NULL UNIQUE
);

CREATE TABLE accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email varchar(320) NOT NULL UNIQUE,
    password_hash text NOT NULL,
    full_name varchar(200) NOT NULL,
    role varchar(16) NOT NULL CHECK (role IN ('USER', 'OPERATOR', 'ADMIN')),
    phone varchar(30) NULL,
    delivery_address varchar(500) NULL,
    email_confirmed boolean NOT NULL DEFAULT false,
    is_logged_in boolean NOT NULL DEFAULT false,
    is_blocked boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id uuid NOT NULL REFERENCES accounts (id) ON DELETE RESTRICT,
    status_code varchar(32) NOT NULL REFERENCES order_statuses (code),
    delivery_address varchar(500) NOT NULL,
    subtotal numeric(12, 2) NOT NULL CHECK (subtotal >= 0),
    discount_percent numeric(5, 2) NOT NULL CHECK (discount_percent BETWEEN 0 AND 15),
    discount_amount numeric(12, 2) NOT NULL CHECK (discount_amount >= 0),
    total_amount numeric(12, 2) NOT NULL CHECK (total_amount >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE order_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id uuid NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    product_id uuid NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0),
    line_total numeric(12, 2) NOT NULL CHECK (line_total >= 0),
    CONSTRAINT unique_product_per_order UNIQUE (order_id, product_id)
);

INSERT INTO order_statuses (code, title, sort_order) VALUES
    ('NEW', 'Новый', 1),
    ('PROCESSING', 'В обработке', 2),
    ('READY', 'Готов к выдаче', 3),
    ('COMPLETED', 'Выполнен', 4),
    ('CANCELLED', 'Отменён', 5);

-- Пароли: User12345! для покупателей, Operator123! для оператора, Admin12345! для администратора.
-- Хэши bcrypt, cost 12.
INSERT INTO accounts (
    id, email, password_hash, full_name, role, phone, delivery_address,
    email_confirmed, is_logged_in, is_blocked
) VALUES
    (
        '11111111-1111-4111-8111-111111111101',
        'client@example.com',
        '$2b$12$YgaHNUkC5FcviMObMXYxme3gf8P0sQYoq9MOqAoOd8fcDcC32AqnC',
        'Иванов Иван Иванович',
        'USER',
        '+375291112233',
        'Минск, ул. Ленина, 10',
        true, false, false
    ),
    (
        '11111111-1111-4111-8111-111111111102',
        'operator@example.com',
        '$2b$12$DqRrTUUjkSu76tpjN4LthOkRwf1CC6xv7Ty6f7uOL5yMW3EvHNLYq',
        'Петрова Анна Сергеевна',
        'OPERATOR',
        '+375291234567',
        NULL,
        true, false, false
    ),
    (
        '11111111-1111-4111-8111-111111111103',
        'admin@example.com',
        '$2b$12$D.XJzeZjZ.XqE2HCVNwbKOozEYZ8xLw2RHD3w95KA879GvIhuvave',
        'Сидоров Павел Олегович',
        'ADMIN',
        NULL,
        NULL,
        true, false, false
    ),
    (
        '11111111-1111-4111-8111-111111111104',
        'blocked@example.com',
        '$2b$12$YgaHNUkC5FcviMObMXYxme3gf8P0sQYoq9MOqAoOd8fcDcC32AqnC',
        'Кузнецов Пётр Николаевич',
        'USER',
        NULL,
        NULL,
        true, false, true
    ),
    (
        '11111111-1111-4111-8111-111111111105',
        'unconfirmed@example.com',
        '$2b$12$YgaHNUkC5FcviMObMXYxme3gf8P0sQYoq9MOqAoOd8fcDcC32AqnC',
        'Соколова Мария Игоревна',
        'USER',
        NULL,
        NULL,
        false, false, false
    );

INSERT INTO product_categories (id, name) VALUES
    ('22222222-2222-4222-8222-222222222201', 'Диваны'),
    ('22222222-2222-4222-8222-222222222202', 'Столы'),
    ('22222222-2222-4222-8222-222222222203', 'Шкафы'),
    ('22222222-2222-4222-8222-222222222204', 'Кресла');

INSERT INTO products (
    id, category_id, name, description, price, stock_quantity, is_available
) VALUES
    (
        '33333333-3333-4333-8333-333333333301',
        '22222222-2222-4222-8222-222222222201',
        'Диван «Комфорт»', 'Трёхместный диван', 1250.00, 5, true
    ),
    (
        '33333333-3333-4333-8333-333333333302',
        '22222222-2222-4222-8222-222222222202',
        'Стол обеденный «Лофт»', 'Обеденный стол из дуба', 780.00, 8, true
    ),
    (
        '33333333-3333-4333-8333-333333333303',
        '22222222-2222-4222-8222-222222222203',
        'Шкаф-купе «Модерн»', 'Двухдверный шкаф купе', 2100.00, 0, false
    ),
    (
        '33333333-3333-4333-8333-333333333304',
        '22222222-2222-4222-8222-222222222204',
        'Кресло «Релакс»', 'Кресло с мягкой обивкой', 420.00, 12, true
    );

INSERT INTO orders (
    id, account_id, status_code, delivery_address,
    subtotal, discount_percent, discount_amount, total_amount, created_at
) VALUES
    (
        '44444444-4444-4444-8444-444444444401',
        '11111111-1111-4111-8111-111111111101',
        'COMPLETED', 'Минск, ул. Ленина, 10',
        1250.00, 0.00, 0.00, 1250.00, '2026-10-05 11:20:00+03'
    ),
    (
        '44444444-4444-4444-8444-444444444402',
        '11111111-1111-4111-8111-111111111101',
        'CANCELLED', 'Минск, ул. Ленина, 10',
        420.00, 1.00, 4.20, 415.80, '2026-10-20 15:05:00+03'
    ),
    (
        '44444444-4444-4444-8444-444444444403',
        '11111111-1111-4111-8111-111111111101',
        'NEW', 'Минск, ул. Ленина, 10',
        1620.00, 1.00, 16.20, 1603.80, '2026-11-10 11:20:00+03'
    ),
    (
        '44444444-4444-4444-8444-444444444404',
        '11111111-1111-4111-8111-111111111101',
        'PROCESSING', 'Минск, ул. Ленина, 10',
        2100.00, 2.00, 42.00, 2058.00, '2026-11-25 09:40:00+03'
    );

INSERT INTO order_items (id, order_id, product_id, quantity, unit_price, line_total) VALUES
    ('55555555-5555-4555-8555-555555555501', '44444444-4444-4444-8444-444444444401', '33333333-3333-4333-8333-333333333301', 1, 1250.00, 1250.00),
    ('55555555-5555-4555-8555-555555555502', '44444444-4444-4444-8444-444444444402', '33333333-3333-4333-8333-333333333304', 1, 420.00, 420.00),
    ('55555555-5555-4555-8555-555555555503', '44444444-4444-4444-8444-444444444403', '33333333-3333-4333-8333-333333333302', 1, 780.00, 780.00),
    ('55555555-5555-4555-8555-555555555504', '44444444-4444-4444-8444-444444444403', '33333333-3333-4333-8333-333333333304', 2, 420.00, 840.00),
    ('55555555-5555-4555-8555-555555555505', '44444444-4444-4444-8444-444444444404', '33333333-3333-4333-8333-333333333303', 1, 2100.00, 2100.00);

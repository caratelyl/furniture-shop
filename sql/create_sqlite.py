"""Создаёт файл furniture_shop.db рядом со скриптом. Повторный запуск перезаписывает базу."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("furniture_shop.db")

SCHEMA = """
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS product_categories;
DROP TABLE IF EXISTS accounts;
DROP TABLE IF EXISTS order_statuses;

CREATE TABLE product_categories (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    id TEXT PRIMARY KEY,
    category_id TEXT NOT NULL REFERENCES product_categories(id),
    name TEXT NOT NULL,
    description TEXT,
    price REAL NOT NULL CHECK (price >= 0),
    stock_quantity INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    is_available INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_statuses (
    code TEXT PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    sort_order INTEGER NOT NULL UNIQUE
);

CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('USER', 'OPERATOR', 'ADMIN')),
    phone TEXT,
    delivery_address TEXT,
    email_confirmed INTEGER NOT NULL DEFAULT 0,
    is_logged_in INTEGER NOT NULL DEFAULT 0,
    is_blocked INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    status_code TEXT NOT NULL REFERENCES order_statuses(code),
    delivery_address TEXT NOT NULL,
    subtotal REAL NOT NULL CHECK (subtotal >= 0),
    discount_percent REAL NOT NULL CHECK (discount_percent BETWEEN 0 AND 15),
    discount_amount REAL NOT NULL CHECK (discount_amount >= 0),
    total_amount REAL NOT NULL CHECK (total_amount >= 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    line_total REAL NOT NULL CHECK (line_total >= 0),
    UNIQUE (order_id, product_id)
);
"""


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()

    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(SCHEMA)

    connection.executemany(
        "INSERT INTO order_statuses (code, title, sort_order) VALUES (?, ?, ?)",
        [
            ("NEW", "Новый", 1),
            ("PROCESSING", "В обработке", 2),
            ("READY", "Готов к выдаче", 3),
            ("COMPLETED", "Выполнен", 4),
            ("CANCELLED", "Отменён", 5),
        ],
    )
    connection.executemany(
        """
        INSERT INTO accounts (
            id, email, password_hash, full_name, role, phone, delivery_address,
            email_confirmed, is_logged_in, is_blocked
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
        """,
        [
            (
                "11111111-1111-4111-8111-111111111101",
                "client@example.com",
                "$2b$12$YgaHNUkC5FcviMObMXYxme3gf8P0sQYoq9MOqAoOd8fcDcC32AqnC",
                "Иванов Иван Иванович",
                "USER",
                "+375291112233",
                "Минск, ул. Ленина, 10",
                1,
                0,
            ),
            (
                "11111111-1111-4111-8111-111111111102",
                "operator@example.com",
                "$2b$12$DqRrTUUjkSu76tpjN4LthOkRwf1CC6xv7Ty6f7uOL5yMW3EvHNLYq",
                "Петрова Анна Сергеевна",
                "OPERATOR",
                "+375291234567",
                None,
                1,
                0,
            ),
            (
                "11111111-1111-4111-8111-111111111103",
                "admin@example.com",
                "$2b$12$D.XJzeZjZ.XqE2HCVNwbKOozEYZ8xLw2RHD3w95KA879GvIhuvave",
                "Сидоров Павел Олегович",
                "ADMIN",
                None,
                None,
                1,
                0,
            ),
            (
                "11111111-1111-4111-8111-111111111104",
                "blocked@example.com",
                "$2b$12$YgaHNUkC5FcviMObMXYxme3gf8P0sQYoq9MOqAoOd8fcDcC32AqnC",
                "Кузнецов Пётр Николаевич",
                "USER",
                None,
                None,
                1,
                1,
            ),
            (
                "11111111-1111-4111-8111-111111111105",
                "unconfirmed@example.com",
                "$2b$12$YgaHNUkC5FcviMObMXYxme3gf8P0sQYoq9MOqAoOd8fcDcC32AqnC",
                "Соколова Мария Игоревна",
                "USER",
                None,
                None,
                0,
                0,
            ),
        ],
    )
    connection.executemany(
        "INSERT INTO product_categories (id, name) VALUES (?, ?)",
        [
            ("22222222-2222-4222-8222-222222222201", "Диваны"),
            ("22222222-2222-4222-8222-222222222202", "Столы"),
            ("22222222-2222-4222-8222-222222222203", "Шкафы"),
            ("22222222-2222-4222-8222-222222222204", "Кресла"),
        ],
    )
    connection.executemany(
        """
        INSERT INTO products (
            id, category_id, name, description, price, stock_quantity, is_available
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "33333333-3333-4333-8333-333333333301",
                "22222222-2222-4222-8222-222222222201",
                "Диван «Комфорт»",
                "Трёхместный диван",
                1250.00,
                5,
                1,
            ),
            (
                "33333333-3333-4333-8333-333333333302",
                "22222222-2222-4222-8222-222222222202",
                "Стол обеденный «Лофт»",
                "Обеденный стол из дуба",
                780.00,
                8,
                1,
            ),
            (
                "33333333-3333-4333-8333-333333333303",
                "22222222-2222-4222-8222-222222222203",
                "Шкаф-купе «Модерн»",
                "Двухдверный шкаф купе",
                2100.00,
                0,
                0,
            ),
            (
                "33333333-3333-4333-8333-333333333304",
                "22222222-2222-4222-8222-222222222204",
                "Кресло «Релакс»",
                "Кресло с мягкой обивкой",
                420.00,
                12,
                1,
            ),
        ],
    )
    connection.executemany(
        """
        INSERT INTO orders (
            id, account_id, status_code, delivery_address,
            subtotal, discount_percent, discount_amount, total_amount, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "44444444-4444-4444-8444-444444444401",
                "11111111-1111-4111-8111-111111111101",
                "COMPLETED",
                "Минск, ул. Ленина, 10",
                1250.00,
                0.00,
                0.00,
                1250.00,
                "2026-10-05 11:20:00",
            ),
            (
                "44444444-4444-4444-8444-444444444402",
                "11111111-1111-4111-8111-111111111101",
                "CANCELLED",
                "Минск, ул. Ленина, 10",
                420.00,
                1.00,
                4.20,
                415.80,
                "2026-10-20 15:05:00",
            ),
            (
                "44444444-4444-4444-8444-444444444403",
                "11111111-1111-4111-8111-111111111101",
                "NEW",
                "Минск, ул. Ленина, 10",
                1620.00,
                1.00,
                16.20,
                1603.80,
                "2026-11-10 11:20:00",
            ),
            (
                "44444444-4444-4444-8444-444444444404",
                "11111111-1111-4111-8111-111111111101",
                "PROCESSING",
                "Минск, ул. Ленина, 10",
                2100.00,
                2.00,
                42.00,
                2058.00,
                "2026-11-25 09:40:00",
            ),
        ],
    )
    connection.executemany(
        """
        INSERT INTO order_items (id, order_id, product_id, quantity, unit_price, line_total)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            ("55555555-5555-4555-8555-555555555501", "44444444-4444-4444-8444-444444444401", "33333333-3333-4333-8333-333333333301", 1, 1250.00, 1250.00),
            ("55555555-5555-4555-8555-555555555502", "44444444-4444-4444-8444-444444444402", "33333333-3333-4333-8333-333333333304", 1, 420.00, 420.00),
            ("55555555-5555-4555-8555-555555555503", "44444444-4444-4444-8444-444444444403", "33333333-3333-4333-8333-333333333302", 1, 780.00, 780.00),
            ("55555555-5555-4555-8555-555555555504", "44444444-4444-4444-8444-444444444403", "33333333-3333-4333-8333-333333333304", 2, 420.00, 840.00),
            ("55555555-5555-4555-8555-555555555505", "44444444-4444-4444-8444-444444444404", "33333333-3333-4333-8333-333333333303", 1, 2100.00, 2100.00),
        ],
    )
    connection.commit()

    products = connection.execute(
        """
        SELECT products.name, product_categories.name, products.price,
               products.stock_quantity, products.is_available
        FROM products
        JOIN product_categories ON product_categories.id = products.category_id
        ORDER BY product_categories.name, products.name
        """
    ).fetchall()
    connection.close()

    print(DB_PATH)
    for row in products:
        print(" | ".join(str(value) for value in row))


if __name__ == "__main__":
    main()

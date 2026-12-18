CREATE TABLE customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    address TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    price INTEGER NOT NULL CHECK(price >= 0),
    stock INTEGER NOT NULL CHECK(stock >= 0)
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created TEXT NOT NULL DEFAULT (date('now','localtime')),
    customer_id INTEGER NOT NULL REFERENCES customers(id)
);

CREATE TABLE items (
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    price INTEGER NOT NULL CHECK(price >= 0),
    PRIMARY KEY(order_id,
    product_id)
);

INSERT INTO customers VALUES (1,'Lina','Sommer','Musterweg 1, Beispielstadt','lina@example.org',''), (2,'Emil','Winter','Radweg 2, Beispielstadt','emil@example.org','');
INSERT INTO products VALUES (1,'Cityrad','7-Gang-Schaltung, blau',54900,4), (2,'Fahrradkorb','Für den Gepäckträger',2495,12), (3,'Klingel','Messing, 55 mm',890,18);
INSERT INTO orders(customer_id) VALUES (1);
INSERT INTO items VALUES (1,2,1,2495),(1,3,2,890);

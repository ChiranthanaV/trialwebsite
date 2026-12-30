-- Open this file in MySQL Workbench and press the lightning button to run it.
USE online_store;

-- Every order with its payment
SELECT o.id AS order_number, o.customer_name, o.phone, o.address, o.pin_code,
       o.total AS order_total, o.status AS order_status,
       p.method, p.amount, p.status AS payment_status, p.reference,
       CONVERT_TZ(p.updated_at, '+00:00', '+05:30') AS payment_time_india
FROM orders o
JOIN payments p ON p.order_id = o.id
ORDER BY p.id DESC;

-- What was bought in each order
SELECT order_id AS order_number, name, quantity, total FROM order_items ORDER BY order_id DESC;

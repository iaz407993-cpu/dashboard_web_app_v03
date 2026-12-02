-- =====================================================================
-- ВАРІАНТ № 03. Завдання 1. PostgreSQL
-- Кейс: Моніторинг подій навчальних серверів
-- =====================================================================

DROP TABLE IF EXISTS server_events;
DROP TABLE IF EXISTS event_types;

-- ---------- Створення таблиць (1:N  event_types.id -> server_events.type_id)
CREATE TABLE event_types (
    id   INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE server_events (
    id          INTEGER PRIMARY KEY,
    server_name VARCHAR(100) NOT NULL,
    severity    INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
    event_time  TIMESTAMP NOT NULL,
    type_id     INTEGER NOT NULL REFERENCES event_types(id)
);

-- ---------- Тестові (синтетичні) дані
INSERT INTO event_types (id, name) VALUES
    (1, 'Вхід користувача'),
    (2, 'Помилка застосунку'),
    (3, 'Перевантаження CPU'),
    (4, 'Резервне копіювання'),
    (5, 'Спроба несанкціонованого доступу');

INSERT INTO server_events (id, server_name, severity, event_time, type_id) VALUES
    (1,  'srv-edu-01', 1, '2026-12-01 08:05', 1),
    (2,  'srv-edu-02', 3, '2026-12-01 08:40', 2),
    (3,  'srv-edu-01', 4, '2026-12-01 09:15', 3),
    (4,  'srv-edu-03', 2, '2026-12-01 10:00', 4),
    (5,  'srv-edu-02', 5, '2026-12-01 10:30', 5),
    (6,  'srv-edu-04', 1, '2026-12-01 11:10', 1),
    (7,  'srv-edu-03', 3, '2026-12-01 12:45', 2),
    (8,  'srv-edu-01', 2, '2026-12-01 13:20', 1),
    (9,  'srv-edu-04', 4, '2026-12-01 14:05', 3),
    (10, 'srv-edu-02', 3, '2026-12-01 15:30', 2),
    (11, 'srv-edu-03', 5, '2026-12-01 16:50', 5),
    (12, 'srv-edu-01', 2, '2026-12-01 18:00', 2);

-- =====================================================================
-- 7 ЗАПИТІВ SELECT
-- =====================================================================

-- 1. SELECT * — усі події серверів
SELECT * FROM server_events;

-- 2. Стовпці — назва сервера та рівень важливості
SELECT server_name, severity FROM server_events;

-- 3. WHERE — події з severity >= 3
SELECT * FROM server_events WHERE severity >= 3;

-- 4. JOIN — сервер та назва типу події
SELECT se.server_name, et.name AS event_type
FROM server_events se
JOIN event_types et ON et.id = se.type_id;

-- 5. GROUP BY — кількість подій за типами
SELECT et.name AS event_type, COUNT(se.id) AS events_count
FROM event_types et
JOIN server_events se ON se.type_id = et.id
GROUP BY et.name;

-- 6. HAVING — типи з кількістю подій понад 2
SELECT et.name AS event_type, COUNT(se.id) AS events_count
FROM event_types et
JOIN server_events se ON se.type_id = et.id
GROUP BY et.name
HAVING COUNT(se.id) > 2;

-- 7. ORDER BY — запит п. 6, відсортований за кількістю за спаданням
SELECT et.name AS event_type, COUNT(se.id) AS events_count
FROM event_types et
JOIN server_events se ON se.type_id = et.id
GROUP BY et.name
HAVING COUNT(se.id) > 2
ORDER BY events_count DESC;

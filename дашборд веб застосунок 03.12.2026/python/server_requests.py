"""Варіант № 03. Завдання 2. Python: функція, цикл і умова."""


def server_requests(n):
    """Сервер працює n годин: щогодини обробляє 20 запитів,
    але кожної четвертої години — лише 10. Повертає загальну кількість."""
    total = 0
    for hour in range(1, n + 1):
        if hour % 4 == 0:      # кожна четверта година
            total += 10
        else:
            total += 20
    return total


if __name__ == "__main__":
    print("server_requests(8) =", server_requests(8), "запитів")  # очікується 140

import psycopg2
from psycopg2 import sql
from faker import Faker
import random
from datetime import timedelta
from tabulate import tabulate

DB_CONFIG = {
    'dbname': 'lease_db',
    'user': 'user',
    'password': 'password',
    'host': 'localhost',
    'port': '5432'
}

fake = Faker('uk_UA')

def get_connection():
    return psycopg2.connect(**DB_CONFIG)

def print_query_result(cursor, title):
    print(f"\n--- {title} ---")
    if cursor.description:
        headers = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        print(tabulate(rows, headers=headers, tablefmt="grid", stralign="left"))
    else:
        print("Виконано успішно.")

def create_tables(cur):
    cur.execute("DROP TABLE IF EXISTS leases CASCADE;")
    cur.execute("DROP TABLE IF EXISTS premises CASCADE;")
    cur.execute("DROP TABLE IF EXISTS tenants CASCADE;")

    cur.execute("""
        CREATE TABLE tenants (
            tenant_id SERIAL PRIMARY KEY,
            company_name VARCHAR(100) NOT NULL,
            manager VARCHAR(100),
            phone VARCHAR(20)
        );
    """)

    cur.execute("""
        CREATE TABLE premises (
            premise_id SERIAL PRIMARY KEY,
            area FLOAT CHECK (area > 0),
            cost_per_m2 DECIMAL(10, 2),
            floor INTEGER,
            has_phone BOOLEAN,
            decoration_type VARCHAR(20) CHECK (decoration_type IN ('звичайне', 'поліпшене', 'євро'))
        );
    """)

    cur.execute("""
        CREATE TABLE leases (
            lease_id SERIAL PRIMARY KEY,
            lease_number VARCHAR(20) UNIQUE,
            start_date DATE,
            duration_days INTEGER,
            purpose VARCHAR(20) CHECK (purpose IN ('офіс', 'кіоск', 'склад')),
            tenant_id INTEGER REFERENCES tenants(tenant_id),
            premise_id INTEGER REFERENCES premises(premise_id)
        );
    """)
    print("Таблиці створено.")

def seed_data(conn, cur):
    tenant_ids = []
    print("Генеруємо орендарів...")
    for _ in range(5):
        cur.execute(
            "INSERT INTO tenants (company_name, manager, phone) VALUES (%s, %s, %s) RETURNING tenant_id",
            (fake.company(), fake.name(), fake.phone_number())
        )
        tenant_ids.append(cur.fetchone()[0])

    premise_ids = []
    decorations = ['звичайне', 'поліпшене', 'євро']
    print("Генеруємо приміщення...")
    for i in range(11):
        cur.execute(
            """INSERT INTO premises (area, cost_per_m2, floor, has_phone, decoration_type) 
               VALUES (%s, %s, %s, %s, %s) RETURNING premise_id""",
            (
                round(random.uniform(20.0, 150.0), 2),
                round(random.uniform(200.0, 1000.0), 2),
                random.randint(1, 10),
                random.choice([True, False]),
                random.choice(decorations)
            )
        )
        premise_ids.append(cur.fetchone()[0])

    purposes = ['офіс', 'кіоск', 'склад']
    print("Генеруємо договори...")
    
    for i in range(11):
        p_id = premise_ids[i]
        cur.execute(
            """INSERT INTO leases (lease_number, start_date, duration_days, purpose, tenant_id, premise_id) 
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                f"D-{random.randint(1000, 9999)}",
                fake.date_between(start_date='-1y', end_date='today'),
                random.choice([30, 90, 180, 365]),
                random.choice(purposes),
                random.choice(tenant_ids),
                p_id
            )
        )
    conn.commit()
    print("Дані успішно заповнено (5 орендарів, 11 приміщень, 11 договорів).")

def run_queries(cur):
    q1 = """
    SELECT t.company_name, t.manager, l.purpose 
    FROM tenants t
    JOIN leases l ON t.tenant_id = l.tenant_id
    WHERE l.purpose = 'склад'
    ORDER BY t.company_name;
    """
    cur.execute(q1)
    print_query_result(cur, "1. Орендарі (Склад), сорт. по назві")

    q2 = """
    SELECT premise_id, area, cost_per_m2, 
           (area * cost_per_m2) as total_rent_price
    FROM premises;
    """
    cur.execute(q2)
    print_query_result(cur, "2. Розрахунок повної вартості оренди")

    q3 = """
    SELECT decoration_type, SUM(area) as total_area
    FROM premises
    GROUP BY decoration_type;
    """
    cur.execute(q3)
    print_query_result(cur, "3. Загальна площа за типом оздоблення")

    q4 = """
    SELECT lease_number, start_date, duration_days, 
           (start_date + duration_days * INTERVAL '1 day') as end_date
    FROM leases;
    """
    cur.execute(q4)
    print_query_result(cur, "4. Розрахунок дати закінчення договору")

    q5 = """
    SELECT 
        p.decoration_type,
        COUNT(*) FILTER (WHERE l.purpose = 'офіс') as office_count,
        COUNT(*) FILTER (WHERE l.purpose = 'кіоск') as kiosk_count,
        COUNT(*) FILTER (WHERE l.purpose = 'склад') as warehouse_count
    FROM premises p
    JOIN leases l ON p.premise_id = l.premise_id
    GROUP BY p.decoration_type;
    """
    cur.execute(q5)
    print_query_result(cur, "5. Перехресний запит (Призначення vs Оздоблення)")

    param = 'євро'
    q6 = """
    SELECT * FROM premises WHERE decoration_type = %s;
    """
    cur.execute(q6, (param,))
    print_query_result(cur, f"6. Запит з параметром: {param}")

def main():
    try:
        conn = get_connection()
        cur = conn.cursor()
        
        print("Підключення встановлено.")
        create_tables(cur)
        seed_data(conn, cur)
        
        cur.execute("SELECT * FROM tenants")
        print_query_result(cur, "ВСІ ОРЕНДАРІ")
        
        cur.execute("SELECT * FROM premises")
        print_query_result(cur, "ВСІ ПРИМІЩЕННЯ")
        
        cur.execute("SELECT * FROM leases")
        print_query_result(cur, "ВСІ ДОГОВОРИ")

        run_queries(cur)

        cur.close()
        conn.close()
    except Exception as e:
        print(f"Помилка: {e}")

if __name__ == "__main__":
    main()
import pymysql

try:
    conn = pymysql.connect(
        host="127.0.0.1",
        user="root",
        password="banking123",
        database="banking_system",
        port=3306,
        connect_timeout=5
    )
    print("✅ MySQL Connected Successfully!")

    cursor = conn.cursor(pymysql.cursors.DictCursor)

    cursor.execute("SHOW TABLES")
    tables = cursor.fetchall()
    print(f"\n✅ Found {len(tables)} tables:")
    for table in tables:
        print(f"   → {list(table.values())[0]}")

    cursor.execute("SELECT username, role FROM user_login")
    users = cursor.fetchall()
    print(f"\n✅ Found {len(users)} users:")
    for user in users:
        print(f"   → {user['username']} ({user['role']})")

    cursor.close()
    conn.close()
    print("\n🎉 EVERYTHING IS WORKING! Ready to build!")

except pymysql.Error as err:
    print(f"❌ MySQL Error: {err}")
except Exception as e:
    print(f"❌ Error: {type(e).__name__}: {e}")
import mysql.connector


def get_db():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="123456",
        database="plant_tracker"
    )

    return conn
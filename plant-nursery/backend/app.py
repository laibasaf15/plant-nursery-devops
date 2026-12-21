
import os
import time
from decimal import Decimal

import mysql.connector
from flask import Flask, jsonify, request

app = Flask(__name__)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "db"),
    "user": os.getenv("DB_USER", "nursery_user"),
    "password": os.getenv("DB_PASSWORD", "nursery_pass"),
    "database": os.getenv("DB_NAME", "nursery_db"),
}

def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def initialize_database():
    for attempt in range(30):
        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS plants (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(120) NOT NULL,
                    category VARCHAR(80) NOT NULL,
                    price DECIMAL(10,2) NOT NULL,
                    quantity INT NOT NULL DEFAULT 0,
                    sunlight VARCHAR(80),
                    watering VARCHAR(80),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sales (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    plant_id INT NOT NULL,
                    plant_name VARCHAR(120) NOT NULL,
                    quantity INT NOT NULL,
                    unit_price DECIMAL(10,2) NOT NULL,
                    total DECIMAL(10,2) NOT NULL,
                    sold_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (plant_id) REFERENCES plants(id)
                )
            """)

            connection.commit()
            cursor.close()
            connection.close()
            print("Database tables are ready.")
            return

        except mysql.connector.Error as error:
            print(f"Database attempt {attempt + 1}/30: {error}")
            time.sleep(2)

    raise RuntimeError("Could not connect to MySQL after 30 attempts.")


def row_to_dict(cursor, row):
    return {
        column[0]: (
            float(value) if isinstance(value, Decimal) else value.isoformat()
            if hasattr(value, "isoformat") else value
        )
        for column, value in zip(cursor.description, row)
    }


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "application": "Plant Nursery Management System"})


@app.get("/api/dashboard")
def dashboard():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS varieties FROM plants")
    varieties = cursor.fetchone()["varieties"]

    cursor.execute("SELECT COALESCE(SUM(quantity), 0) AS stock FROM plants")
    stock = cursor.fetchone()["stock"]

    cursor.execute("SELECT COUNT(*) AS low_stock FROM plants WHERE quantity <= 5")
    low_stock = cursor.fetchone()["low_stock"]

    cursor.execute("SELECT COALESCE(SUM(total), 0) AS revenue FROM sales")
    revenue = cursor.fetchone()["revenue"]

    cursor.close()
    connection.close()

    return jsonify({
        "varieties": varieties,
        "stock": stock,
        "low_stock": low_stock,
        "revenue": float(revenue),
    })


@app.get("/api/plants")
def get_plants():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    query = "SELECT * FROM plants WHERE name LIKE %s"
    params = [f"%{search}%"]

    if category:
        query += " AND category = %s"
        params.append(category)

    query += " ORDER BY created_at DESC"
    cursor.execute(query, params)
    plants = cursor.fetchall()

    for plant in plants:
        plant["price"] = float(plant["price"])
        plant["created_at"] = plant["created_at"].isoformat()

    cursor.close()
    connection.close()
    return jsonify(plants)


@app.post("/api/plants")
def add_plant():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    category = str(data.get("category", "")).strip()
    sunlight = str(data.get("sunlight", "")).strip()
    watering = str(data.get("watering", "")).strip()

    try:
        price = float(data.get("price"))
        quantity = int(data.get("quantity"))
    except (TypeError, ValueError):
        return jsonify({"error": "Enter a valid price and quantity."}), 400

    if not name or not category:
        return jsonify({"error": "Plant name and category are required."}), 400

    if price <= 0 or quantity < 0 or price > 10000000:
        return jsonify({"error": "Price must be positive and quantity cannot be negative."}), 400

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO plants (name, category, price, quantity, sunlight, watering)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (name, category, price, quantity, sunlight, watering))

    connection.commit()
    plant_id = cursor.lastrowid
    cursor.close()
    connection.close()

    return jsonify({"message": "Plant added successfully.", "id": plant_id}), 201


@app.put("/api/plants/<int:plant_id>")
def update_plant(plant_id):
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    category = str(data.get("category", "")).strip()
    sunlight = str(data.get("sunlight", "")).strip()
    watering = str(data.get("watering", "")).strip()

    try:
        price = float(data.get("price"))
        quantity = int(data.get("quantity"))
    except (TypeError, ValueError):
        return jsonify({"error": "Enter a valid price and quantity."}), 400

    if not name or not category or price <= 0 or quantity < 0:
        return jsonify({"error": "Check the plant details and try again."}), 400

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE plants
        SET name=%s, category=%s, price=%s, quantity=%s,
            sunlight=%s, watering=%s
        WHERE id=%s
    """, (name, category, price, quantity, sunlight, watering, plant_id))

    connection.commit()
    updated = cursor.rowcount
    cursor.close()
    connection.close()

    if not updated:
        return jsonify({"error": "Plant not found."}), 404

    return jsonify({"message": "Plant updated successfully."})


@app.delete("/api/plants/<int:plant_id>")
def delete_plant(plant_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM sales WHERE plant_id=%s", (plant_id,))
    has_sales = cursor.fetchone()[0] > 0

    if has_sales:
        cursor.close()
        connection.close()
        return jsonify({"error": "This plant has sales records and cannot be deleted."}), 409

    cursor.execute("DELETE FROM plants WHERE id=%s", (plant_id,))
    connection.commit()
    deleted = cursor.rowcount

    cursor.close()
    connection.close()

    if not deleted:
        return jsonify({"error": "Plant not found."}), 404

    return jsonify({"message": "Plant deleted successfully."})


@app.post("/api/sales")
def create_sale():
    data = request.get_json(silent=True) or {}

    try:
        plant_id = int(data.get("plant_id"))
        quantity = int(data.get("quantity"))
    except (TypeError, ValueError):
        return jsonify({"error": "Select a plant and enter a valid quantity."}), 400

    if quantity <= 0:
        return jsonify({"error": "Sale quantity must be greater than zero."}), 400

    connection = get_connection()
    connection.start_transaction()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM plants WHERE id=%s FOR UPDATE",
            (plant_id,)
        )
        plant = cursor.fetchone()

        if not plant:
            connection.rollback()
            return jsonify({"error": "Plant not found."}), 404

        if plant["quantity"] < quantity:
            connection.rollback()
            return jsonify({"error": "Not enough stock available."}), 400

        unit_price = plant["price"]
        total = unit_price * quantity

        cursor.execute(
            "UPDATE plants SET quantity=quantity-%s WHERE id=%s",
            (quantity, plant_id)
        )

        cursor.execute("""
            INSERT INTO sales (plant_id, plant_name, quantity, unit_price, total)
            VALUES (%s, %s, %s, %s, %s)
        """, (plant_id, plant["name"], quantity, unit_price, total))

        sale_id = cursor.lastrowid
        connection.commit()

        return jsonify({
            "message": "Sale recorded successfully.",
            "sale_id": sale_id,
            "total": float(total)
        }), 201

    except mysql.connector.Error:
        connection.rollback()
        return jsonify({"error": "Could not record sale."}), 500

    finally:
        cursor.close()
        connection.close()


@app.get("/api/sales")
def get_sales():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM sales ORDER BY sold_at DESC")
    sales = cursor.fetchall()

    for sale in sales:
        sale["unit_price"] = float(sale["unit_price"])
        sale["total"] = float(sale["total"])
        sale["sold_at"] = sale["sold_at"].isoformat()

    cursor.close()
    connection.close()
    return jsonify(sales)


if __name__ == "__main__":
    initialize_database()
    app.run(host="0.0.0.0", port=5000)

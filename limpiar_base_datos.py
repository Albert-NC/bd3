import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "cz")
DB_PASSWORD = os.getenv("DB_PASSWORD", "123456")
DB_NAME = os.getenv("DB_NAME", "tiendaPanDulce")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

print(f"[*] Conectando a MySQL en {DB_HOST}:{DB_PORT} para limpiar datos de prueba...")

try:
    engine = create_engine(DATABASE_URL, echo=False)
    with engine.begin() as connection:
        # Desactivar restricciones de clave foránea temporalmente
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        
        # Vaciar tablas operacionales de prueba
        print("[*] Vaciando tabla de detalles de venta...")
        connection.execute(text("TRUNCATE TABLE detalle_venta;"))
        
        print("[*] Vaciando tabla de métodos de pago...")
        connection.execute(text("TRUNCATE TABLE metodo_pago;"))
        
        print("[*] Vaciando tabla de pagos...")
        connection.execute(text("TRUNCATE TABLE pago;"))
        
        print("[*] Vaciando tabla de ventas...")
        connection.execute(text("TRUNCATE TABLE venta;"))
        
        print("[*] Vaciando tabla de productos...")
        connection.execute(text("TRUNCATE TABLE producto;"))
        
        print("[*] Vaciando tabla de clientes...")
        connection.execute(text("TRUNCATE TABLE cliente;"))
        
        # Volver a activar restricciones
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        
    print("[+] ¡Limpieza completada! Los productos y ventas de prueba han sido eliminados.")
    print("[+] Los catálogos base (categorías, tipo de pago, etc.) se mantienen para que puedas registrar tus productos en español.")
except Exception as e:
    print(f"[!] Error al limpiar la base de datos: {e}")

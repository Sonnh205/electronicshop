import mysql.connector
from mysql.connector import pooling
from config import Config

_pool = pooling.MySQLConnectionPool(
    pool_name="dienmay_pool",
    pool_size=10,
    **Config.DB_CONFIG,
)


def get_conn():
    return _pool.get_connection()
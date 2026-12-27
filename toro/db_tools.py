from contextlib import closing
import sqlite3

DATABASE_PATH = "./data/video_ids.db"

def prepare_db():
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()

        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS videos
                       (
                           file_id
                           VARCHAR
                       (
                           255
                       ),
                           platform_id VARCHAR
                       (
                           255
                       ),
                           platform VARCHAR
                       (
                           255
                       ),
                           media_type VARCHAR
                       (
                           255
                       ),
                           PRIMARY KEY(file_id, platform_id, platform)
                           );""")

        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS descriptions
                       (
                           description
                           TEXT
                       (
                           255
                       ),
                           platform_id VARCHAR
                       (
                           255
                       ) PRIMARY KEY,
                           platform VARCHAR
                       (
                           255
                       )
                           );""")
        connection.commit()


def get_number_of_media_by_platform_id(platform_id: str) -> int:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       SELECT COUNT(*)
                       FROM videos
                       WHERE platform_id = "{platform_id}";""")

        return cursor.fetchone()[0]


def get_number_of_descriptions_by_platform_id(platform_id: str) -> int:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       SELECT COUNT(*)
                       FROM descriptions
                       WHERE platform_id = "{platform_id}";""")

        return cursor.fetchone()[0]


def add_video(file_id: str, platform_id: str, platform: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                           INSERT INTO videos VALUES ("{file_id}", "{platform_id}", "{platform}", "video");""")

        connection.commit()


def add_photo(file_id: str, platform_id: str, platform: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       INSERT INTO videos VALUES ("{file_id}", "{platform_id}", "{platform}", "photo");""")

        connection.commit()


def add_gif(file_id: str, platform_id: str, platform: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       INSERT INTO videos VALUES ("{file_id}", "{platform_id}", "{platform}", "gif");""")

        connection.commit()


def add_sound(file_id: str, platform_id: str, platform: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                           INSERT INTO videos VALUES ("{file_id}", "{platform_id}", "{platform}", "sound");""")

        connection.commit()


def add_description(description: str, platform_id: str, platform: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        query = ("""
                           INSERT INTO descriptions VALUES (?, ?, ?);""")
        cursor.execute(query, (description, platform_id, platform))

        connection.commit()


def get_first_media(platform_id: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       SELECT *
                       FROM videos AS v
                       WHERE v.platform_id = "{platform_id}";""")

        return cursor.fetchone()


def get_first_sound(platform_id: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       SELECT *
                       FROM videos AS v
                       WHERE v.platform_id = "{platform_id}" AND v.media_type="sound";""")

        return cursor.fetchone()

def get_first_description(platform_id: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       SELECT *
                       FROM descriptions AS d
                       WHERE d.platform_id = "{platform_id}";""")

        return cursor.fetchone()


def get_all_media(platform_id: str):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.cursor()
        cursor.execute(f"""
                       SELECT *
                       FROM videos AS v
                       WHERE v.platform_id = "{platform_id}";""")

        return cursor.fetchall()

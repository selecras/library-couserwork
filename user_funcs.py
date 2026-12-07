import sqlite3 as sq
from contextlib import closing
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError, VerificationError
from sql_funcs import select_records, PATH, insert_any_sql


class RegisterError(Enum):
    INVALID_USERNAME = auto()
    INVALID_PASSWORD = auto()
    USERNAME_TAKEN = auto()
    DATABASE_ERROR = auto()
    PASSWORD_HASH_ERROR = auto()
    PASSWORDS_NOT_MATCH = auto()


class LoginError(Enum):
    WRONG_LOGIN_OR_PASSWORD = auto()


class DeletionError(Enum):
    ACTIVE_LOANS = auto()
    DATABASE_ERROR = auto()
    UNKNOWN_ERROR = auto()


ph = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)


def hash_password(password: str) -> str | None:
    try:
        return ph.hash(password)
    except Exception as e:
        print(f"[ERROR] {e}")
        return None


def verify_password(hashed: str, password: str) -> bool:
    try:
        return ph.verify(hashed, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as e:
        print(f"[ERROR] {e}")
        return False


def validate_password(password: str) -> bool:
    upper_alp = "QWERTYUIOPASDFGHJKLZCVBNM"
    lower_alp = "qwertyuiopasdfghjklzxcvbnm"
    nums = "0123456789"
    special = "_-.!@#$%^&*()+=[];:,<>"
    check_low = False
    check_up = False
    check_num = False
    check_spec = False

    if not password:
        return False

    if not (8 <= len(password) <= 64):
        return False

    if any(i for i in password if i not in upper_alp + lower_alp + nums + special):
        return False

    for letter in password:
        if letter in upper_alp:
            check_up = True
        if letter in lower_alp:
            check_low = True
        if letter in nums:
            check_num = True
        if letter in special:
            check_spec = True
        if all((check_up, check_low, check_num, check_spec)):
            return True
    return False


def validate_username(username: str) -> bool:
    alp = "qwertyuiopasdfghjklzxcvbnm1234567890_-."
    not_first = "_-."

    if not username:
        return False

    if not (3 <= len(username) <= 16):
        return False

    if username[0] in not_first:
        return False

    for letter in username:
        if letter.lower() not in alp:
            return False

    return True


def register(
    username: str, password: str, password_repeat: str, path: str = PATH
) -> tuple[int | None, RegisterError | None]:
    if password != password_repeat:
        return None, RegisterError.PASSWORDS_NOT_MATCH

    username = username.strip().lower()

    if not validate_username(username):
        return None, RegisterError.INVALID_USERNAME
    if not validate_password(password):
        return None, RegisterError.INVALID_PASSWORD

    password_hash = hash_password(password)
    if not password_hash:
        return None, RegisterError.PASSWORD_HASH_ERROR

    try:
        with closing(sq.connect(path, autocommit=True, timeout=10)) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("BEGIN IMMEDIATE")

            try:
                user_id = conn.execute(
                    """
                INSERT INTO users
                (username, password_hash, role) VALUES (?, ?, ?)""",
                    (username, password_hash, "reader"),
                ).lastrowid
            except sq.IntegrityError:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                    return None, RegisterError.USERNAME_TAKEN
                raise
            except sq.Error:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

            conn.execute("COMMIT")
    except sq.Error:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        return None, RegisterError.DATABASE_ERROR

    return user_id, None


def login(
    username: str, password: str, path: str = PATH
) -> tuple[int | None, LoginError | Exception | None]:

    username = username.strip().lower()
    user, error = select_records(
        param_names=("username",), params=(username,), table="users", path=path
    )

    if error is not None:
        return None, error

    if not user or user["deleted_at"] is not None:
        return None, LoginError.WRONG_LOGIN_OR_PASSWORD

    if not verify_password(user["password_hash"], password):
        return None, LoginError.WRONG_LOGIN_OR_PASSWORD

    return user["user_id"], None


def delete_user(user_id: int, path: str = PATH) -> tuple[bool, DeletionError | None]:
    connection_created = False

    try:
        with closing(sq.connect(path, timeout=10, autocommit=True)) as conn:
            connection_created = True
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("BEGIN IMMEDIATE")

            loaned_books = conn.execute(
                """
            SELECT 1 FROM loans 
            WHERE reader_id = ?
                AND returned_at IS NULL""",
                (user_id,),
            ).fetchone()

            if loaned_books:
                conn.execute("ROLLBACK")
                return False, DeletionError.ACTIVE_LOANS

            is_updated = conn.execute(
                """
            UPDATE users
            SET deleted_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
                AND deleted_at IS NULL""",
                (user_id,),
            ).rowcount

            if is_updated != 1:
                conn.execute("ROLLBACK")
                return False, DeletionError.UNKNOWN_ERROR

            conn.execute("COMMIT")
        return True, None
    except sq.Error as e:
        if connection_created:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
        print(f"[ERROR] {e}")
        return False, DeletionError.DATABASE_ERROR


def get_current_user(session) -> dict | None:
    if not session:
        return None
    user_id = session.get("user_id")
    if user_id is None:
        return None

    user, error = select_records(("user_id",), (user_id,), "users")
    if user is None or user["deleted_at"] is not None or error is not None:
        return None

    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "role": user["role"],
        "created_at": user["created_at"],
    }

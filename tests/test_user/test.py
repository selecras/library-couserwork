from contextlib import closing
import sqlite3 as sq
from sql_funcs import init_db, select_records
from user_funcs import register, login, delete_user
from user_funcs import RegisterError


def test_users_registration(test_db):
    init_db(test_db)
    result, error = register("Sharipov_Timur", "qwe123!@#QWERTY", "qwe123!@#QWERTY", path=test_db)
    assert result is not None
    assert error is None
    user = select_records(("username",), ("sharipov_timur",), table='users', fetch='all', path=test_db)
    assert len(user) == 1


def test_double_registration(test_db):
    init_db(test_db)
    result_first, error_none = register("Sharipov_Timur", "qwe123!@#QWERTY", "qwe123!@#QWERTY", path=test_db)
    result_second, error = register(" sharipov_timur  ", "abdsaOUFw92!)$", "abdsaOUFw92!)$", path=test_db)
    assert result_first is not None
    assert error_none is None

    assert result_second is None
    assert error is RegisterError.USERNAME_TAKEN

    users = select_records(("username",), ("sharipov_timur",), fetch='all', table='users', path=test_db)
    assert len(users) == 1


def test_invalid_registration(test_db):
    init_db(test_db)
    result_first, error1 = register("timur!@#", "qwe123!@#QWERTY", "qwe123!@#QWERTY", path=test_db)
    result_second, error2 = register("sorphq123", "qwerty123", "qwerty123", path=test_db)
    result_third, error3 = register("is@#!", "12345678901234567890", "12345678901234567890", path=test_db)
    assert result_first is None
    assert error1 is not None

    assert result_second is None
    assert error2 is not None

    assert result_third is None
    assert error3 is not None

    with closing(sq.connect(test_db)) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    assert count == 0


def test_login(test_db):
    init_db(test_db)
    register("Sharipov_Timur", "qwe123!@#QWERTY", "qwe123!@#QWERTY", path=test_db)
    result_correct, error_none = login(" sharipov_timur  ", "qwe123!@#QWERTY", path=test_db)
    result_incorrect, error = login(" sharipov_timur  ", "qwe123123213!", path=test_db)
    assert result_correct is not None
    assert error_none is None

    assert result_incorrect is None
    assert error is not None


def test_soft_delete(test_db):
    init_db(test_db)
    register("Sharipov_Timur", "qwe123!@#QWERTY", "qwe123!@#QWERTY", path=test_db)
    result, error = delete_user(1, test_db) # user_id = 1 т.к. наша учётка -- это единственная запись во временной бд
    assert result is True
    assert error is None

    user = select_records(("username",), ("sharipov_timur",), table='users', path=test_db)
    assert user["deleted_at"] is not None # Проверяем, что ячейка deleted_at заполнена, т.е. аккаунт удалён


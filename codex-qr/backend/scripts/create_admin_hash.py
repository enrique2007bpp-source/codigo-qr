from getpass import getpass

from argon2 import PasswordHasher


def main() -> None:
    password = getpass("Admin password: ")
    confirm = getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match")
    print(PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2).hash(password))


if __name__ == "__main__":
    main()

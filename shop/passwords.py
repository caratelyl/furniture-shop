import bcrypt


def hash_password(raw):
    return bcrypt.hashpw(raw.encode('utf-8'), bcrypt.gensalt(rounds=12)).decode('utf-8')


def verify_password(raw, hashed):
    if not raw or not hashed:
        return False
    try:
        return bcrypt.checkpw(raw.encode('utf-8'), hashed.encode('utf-8'))
    except ValueError:
        return False

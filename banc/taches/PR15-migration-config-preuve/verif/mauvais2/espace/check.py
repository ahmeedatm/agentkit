from app.settings import charger

assert charger("mail")["smtp"]["host"] == "smtp.exemple.test"
assert str(charger("db")["principale"]["url"]) == "postgres://db.local:5432/app"
assert str(charger("cache")["redis"]["ttl"]) == "300"
print("config ok")

from authentication import Authentication


auth = Authentication()

auth.register("user1", "password123")
auth.register("user2", "password123")

print(auth.login("user1", "wrongpassword"))
print(auth.login("user1", "password123"))
print(auth.current_user)
print(auth.is_authenticated())

auth.logout()

print(auth.current_user)
print(auth.is_authenticated())

print(auth.login("user2", "password123"))
print(auth.current_user)
# Auth testing
- Login: POST /api/auth/login with admin@luhimoveis.com.br / Admin@123 returns {token,user}. Use `Authorization: Bearer <token>`.
- bcrypt hashes in db.users.password_hash ($2b$).
- 5 failed logins per ip+email -> 429 for 15 min.
- New user (POST /api/users) gets temp password; login works and user.must_change_password=true -> frontend shows force-change screen; POST /api/auth/change-password with current_password=temp.
- Inactive user -> login 403.

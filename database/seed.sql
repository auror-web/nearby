USE nearby;

INSERT INTO users (username, password_hash) VALUES
  ('anna', 'scrypt:32768:8:1$4mc8w1bcJHM5iAwZ$70a8f1494a9251f8304db92eee0d3d44778068d6d8490f88dd0bc27139d72cda23df72cf2afda8f055b3462a70d64cf4527771c5416c0fda6f6c2d4cb5271fea'),
  ('luca', 'scrypt:32768:8:1$4mc8w1bcJHM5iAwZ$70a8f1494a9251f8304db92eee0d3d44778068d6d8490f88dd0bc27139d72cda23df72cf2afda8f055b3462a70d64cf4527771c5416c0fda6f6c2d4cb5271fea');

INSERT INTO rooms (owner_id, name, capacity)
VALUES ((SELECT id FROM users WHERE username = 'anna'), 'Chat Room A', 10);
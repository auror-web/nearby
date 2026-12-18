USE nearby;
SET SQL_SAFE_UPDATES = 0;
START TRANSACTION;

DELETE FROM nearby.messages      WHERE room_id IN (1,2,3,4,15,20,21,22);
DELETE FROM nearby.drawings      WHERE room_id IN (1,2,3,4,15,20,21,22);
DELETE FROM nearby.room_members  WHERE room_id IN (1,2,3,4,15,20,21,22);
DELETE FROM nearby.join_requests WHERE room_id IN (1,2,3,4,15,20,21,22);
DELETE FROM nearby.rooms         WHERE id      IN (1,2,3,4,15,20,21,22);

-- controllo: devono restare solo le stanze di aurora
SELECT r.id, r.name, u.username AS creatore
FROM nearby.rooms r JOIN nearby.users u ON u.id = r.owner_id
ORDER BY r.id;
COMMIT;
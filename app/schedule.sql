SELECT s.tech, to_char(s.slot,'HH24:MI') AS slot, s.visit, c.name,
       v.status, s.dispatch, s.reason
FROM schedule s JOIN visits v ON (v.day,v.id)=(s.day,s.visit)
JOIN customers c ON c.id=v.customer
WHERE s.day = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY s.tech, s.slot;

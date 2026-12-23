WITH pairs AS (
  SELECT shipment, t, c, state, gap,
         lead(t) OVER w AS finish,
         lead(c) OVER w AS next_c,
         lead(state) OVER w AS next_state
  FROM points
  WINDOW w AS (PARTITION BY shipment ORDER BY t)
)
SELECT shipment, datetime(t, 'unixepoch'), datetime(finish, 'unixepoch'), c, next_c,
       CASE
         WHEN state = 'MISSING' OR next_state = 'MISSING' OR finish - t > gap THEN 'GAP'
         WHEN state <> next_state THEN 'CHANGE'
         ELSE state
       END AS classification,
       finish - t AS seconds
FROM pairs WHERE finish IS NOT NULL
ORDER BY shipment, t

-- What people joined for: the first thing they played. Some never played anything, and they count too.
select c.user_id, c.joined, c.cancelled, c.app, coalesce(t.kind, 'Never watched') as joined_for
from customers c left join (select user_id, arg_min(title, (started_at, play_id)) as title from plays group by 1) f using (user_id) left join titles t using (title)

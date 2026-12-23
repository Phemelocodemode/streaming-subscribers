-- One row for each play: local time, minutes in both versions of the app, no staff accounts.
select play_id, user_id::int as user_id, title, episode::int as episode, started_at::timestamp + interval 2 hour as started_at,
    (started_at::timestamp + interval 2 hour)::date as play_date, coalesce(minutes, watched_ms / 60000)::int as minutes, device
from read_json($FILES, format = 'newline_delimited', columns = {play_id: 'varchar', user_id: 'varchar', title: 'varchar', episode: 'int', started_at: 'varchar', minutes: 'int', watched_ms: 'bigint', device: 'varchar'})
where user_id not like 'staff%'

"""Account-level use of the workbench, without exporting conversation content."""

from datetime import timedelta

from flask import jsonify, request

from c03.app import BoundaryError


WINDOWS = {'all': None, '30': 30, '7': 7}
WORKBENCH_TIMEZONE = 'Asia/Shanghai'
HEATMAP_DAYS = 182
TOKEN_RETENTION_DAYS = 90
MODEL_ROWS = 20


def usage_metrics(store, user_id, period):
    days = WINDOWS[period]
    with store.connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        today = conn.execute("SELECT (CURRENT_TIMESTAMP AT TIME ZONE %s)::date AS today",
                             (WORKBENCH_TIMEZONE,)).fetchone()['today']
        since = today - timedelta(days=days - 1) if days else None
        start = today - timedelta(days=(days or HEATMAP_DAYS) - 1)
        if since is None:
            conversations = conn.execute('''
                SELECT count(*) AS total FROM chat_conversations WHERE user_id = %s
            ''', (user_id,)).fetchone()['total']
        else:
            conversations = conn.execute('''
                SELECT count(DISTINCT link.conversation_id) AS total
                FROM chat_conversation_turns link
                JOIN chat_turns t ON (t.user_id, t.id) = (link.user_id, link.turn_id)
                WHERE link.user_id = %s AND NOT link.inherited
                  AND COALESCE(t.created_at, t.updated_at) >= %s::timestamp AT TIME ZONE %s
            ''', (user_id, since, WORKBENCH_TIMEZONE)).fetchone()['total']
        activity = conn.execute('''
            WITH rounds AS (
                SELECT COALESCE(created_at, updated_at) AT TIME ZONE %s AS occurred,
                       receipt ? 'reply' OR receipt->'next_step'->>'type' = 'clarify' AS answered
                FROM chat_turns WHERE user_id = %s
                  AND (%s::date IS NULL OR COALESCE(created_at, updated_at) >= %s::timestamp AT TIME ZONE %s)
            )
            SELECT occurred::date AS day, EXTRACT(HOUR FROM occurred)::int AS hour,
                   count(*) AS turns, count(*) FILTER (WHERE answered) AS replies
            FROM rounds
            GROUP BY GROUPING SETS ((occurred::date), (EXTRACT(HOUR FROM occurred)::int))
        ''', (WORKBENCH_TIMEZONE, user_id, since, since, WORKBENCH_TIMEZONE)).fetchall()
        models = conn.execute('''
            WITH by_model AS (
                SELECT provider, model, sum(calls)::bigint AS calls, sum(reported_calls)::bigint AS reported_calls,
                       sum(input_tokens)::bigint AS input_tokens, sum(output_tokens)::bigint AS output_tokens
                FROM chat_model_usage
                WHERE user_id = %s AND day >= CURRENT_DATE - (%s - 1)
                GROUP BY provider, model
            )
            SELECT *, sum(calls) OVER ()::bigint AS total_calls, sum(reported_calls) OVER ()::bigint AS total_reported,
                   sum(input_tokens + output_tokens) OVER ()::bigint AS total_tokens
            FROM by_model ORDER BY calls DESC, provider, model LIMIT %s
        ''', (user_id, days or TOKEN_RETENTION_DAYS, MODEL_ROWS)).fetchall()

    daily = {item['day']: item['turns'] for item in activity if item['day'] is not None}
    peak = min((item for item in activity if item['hour'] is not None),
               key=lambda item: (-item['turns'], item['hour']), default=None)
    most_used = models[0] if models else None
    calendar = []
    for offset in range((today - start).days + 1):
        day = start + timedelta(days=offset)
        calendar.append({'date': day.isoformat(), 'turns': daily.get(day, 0)})
    return {
        'period': period,
        'timezone': WORKBENCH_TIMEZONE,
        'token_retention_days': TOKEN_RETENTION_DAYS,
        'summary': {
            'conversations': conversations,
            'messages': sum(item['turns'] + item['replies'] for item in activity if item['day'] is not None),
            'active_days': len(daily),
            'peak_hour': peak['hour'] if peak else None,
            'model': {field: most_used[field] for field in ('provider', 'model')} if most_used else None,
            'calls': most_used['total_calls'] if most_used else 0,
            'reported_calls': most_used['total_reported'] if most_used else 0,
            'tokens': most_used['total_tokens'] if most_used and most_used['total_reported'] else None,
        },
        'activity': calendar,
        'models': [{field: item[field] for field in ('provider', 'model', 'calls', 'reported_calls',
                                                    'input_tokens', 'output_tokens')}
                   for item in models],
    }


def register_metrics(blueprint, api, store, principal):
    @blueprint.get(api + '/metrics')
    def metrics():
        user, _ = principal()
        period = request.args.get('days', 'all')
        if set(request.args) - {'days'} or len(request.args.getlist('days')) > 1 or period not in WINDOWS:
            raise BoundaryError('INVALID_REQUEST', 400)
        return jsonify(usage_metrics(store, user['id'], period))

"""AI predictions log data access operations."""

import json
from config.db import get_db


class PredictionModel:
    """Operations for the predictions table."""

    @staticmethod
    def save_prediction(
        user_id: int | None,
        prediction_type: str,
        product_name: str,
        category: str,
        input_payload: dict,
        result_payload: dict,
        model_used: str,
    ) -> int:
        db = get_db()
        cur = db.execute(
            """INSERT INTO predictions
               (user_id, prediction_type, product_name, category, input_payload, result_payload, model_used)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                prediction_type,
                product_name.strip(),
                category.strip(),
                json.dumps(input_payload),
                json.dumps(result_payload),
                model_used,
            ),
        )
        db.commit()
        return cur.lastrowid

    @staticmethod
    def list_for_user(user_id: int, limit: int = 10):
        db = get_db()
        rows = db.execute(
            """SELECT * FROM predictions
               WHERE user_id = ?
               ORDER BY created_at DESC, id DESC
               LIMIT ?""",
            (user_id, limit),
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            d["input_payload"] = json.loads(d["input_payload"])
            d["result_payload"] = json.loads(d["result_payload"])
            results.append(d)
        return results

from sf2.handlers.base import run_qa_handler
from sf2.qa_gates import run_qa_spec


def handler(event, context=None):
    return run_qa_handler(event, context, gate_name="spec", gate_fn=run_qa_spec)


def lambda_handler(event, context):
    return handler(event, context)

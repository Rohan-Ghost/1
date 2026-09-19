from sf2.handlers.base import run_qa_handler
from sf2.qa_gates import run_qa_backend


def handler(event, context=None):
    return run_qa_handler(event, context, gate_name="backend", gate_fn=run_qa_backend)


def lambda_handler(event, context):
    return handler(event, context)

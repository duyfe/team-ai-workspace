"""Extractor plugins — each exposes extract(ctx: Context) -> None and writes into ctx.graph.

ORDER matters: ts_js (then vue_sfc) parse files once into ctx.parsed; framework and call extractors reuse those
trees; env_scan runs after them; terraform/python/contentful are independent.
"""
from . import contentful, env_scan, express, firebase_functions, http_call, nextjs, python, terraform, ts_js, vue_sfc

ORDER = ["ts_js", "vue_sfc", "express", "nextjs", "firebase_functions", "http_call", "env_scan", "terraform", "python", "contentful"]
EXTRACTORS = {
    "ts_js": ts_js.extract,
    "vue_sfc": vue_sfc.extract,
    "express": express.extract,
    "nextjs": nextjs.extract,
    "firebase_functions": firebase_functions.extract,
    "http_call": http_call.extract,
    "env_scan": env_scan.extract,
    "terraform": terraform.extract,
    "python": python.extract,
    "contentful": contentful.extract,
}

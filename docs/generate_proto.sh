#!/bin/bash
# Regenerate protobuf Python files from api.proto
# Requires: pip install grpcio-tools
set -e
cd "$(dirname "$0")"
python3 -m grpc_tools.protoc \
    -I . \
    --python_out=. \
    api.proto
echo "Generated api_pb2.py"

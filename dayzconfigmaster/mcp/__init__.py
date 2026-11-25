# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

# MCP package for DayZConfigMaster

"""
Model Context Protocol server package.

Provides JSON-RPC interface for AI agent automation.

.. warning::
   EXPERIMENTAL. This package is not wired into the GUI or CLI and its
   transports have not had a security review. The Unix socket transport is
   owner-only (0600). Expect breaking changes or removal (see audit plan
   item 3.6).
"""

from .server import MCPServer, create_server, MCPRestHandler

__all__ = ['MCPServer', 'create_server', 'MCPRestHandler']
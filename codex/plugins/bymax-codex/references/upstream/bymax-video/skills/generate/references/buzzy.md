# Buzzy

Buzzy (buzzy.now) is a hosted video-generation service that offers several
video models behind one account. It is optional: nothing in the house style
needs it, and it is used when the user asks for it or for a model another
connector does not offer.

## Adding it

Buzzy publishes a remote MCP server at `https://mcp.buzzy.now/mcp`. The user
adds it and signs in; this plugin does neither:

```text
claude mcp add --transport http buzzy https://mcp.buzzy.now/mcp
```

A session started before the server was added does not have its tools.

## Using it

Buzzy publishes no tool reference this plugin could quote, so nothing about
its tools is assumed:

1. Find the connector's tools in the session's tool list and read each
   tool's own description and schema.
2. Find the read-only call (an account, a balance or a model list) and use
   only that as the probe.
3. A model shown in the service's interface by a marketing name is not
   necessarily the identifier a tool accepts. Take the identifier from the
   tool's own list.
4. Ask the tool for the price of the call before the permission question.
   When it gives none, say the price is unknown and state the balance.

## Rules

- The same gate as every paid call. On Buzzy treat a failed generation as
  spent: read the error and fix the input before asking to retry.
- The same inputs fail here as anywhere: an aspect ratio left automatic, a
  start frame that is not the film's ratio, a prompt that names a motion and
  not a pose. `runway.md` lists them.
- Download every result into the film's folder at once.

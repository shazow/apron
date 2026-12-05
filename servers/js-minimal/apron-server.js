// Apron Chat v11 for trusted, compliant clients. Requires Bun; no dependencies.
// Run: bun apron-server.js
// LAN: HOST=0.0.0.0 PORT=8765 bun apron-server.js
// One room, guest identities, names, replies, and the latest 1,000 log records
// of RAM history. Restart clears history; reconnect assigns a new identity. No
// retry deduplication, edits, room changes, reactions, ext, uploads, credentials,
// or rate limits. Invalid JSON gets parse_error, and a frame that is neither a
// request nor a notification gets invalid_request; malformed params may close
// the connection.

const greeting = { apron: 11, agent: "apron-bun/11", auth: ["guest"], capabilities: ["history"] };
const log = []; // Room and message records, ascending by log_id.
let lastLogId = 0;

function nextLogId() {
  lastLogId = Math.max(Date.now(), lastLogId + 1);
  return String(lastLogId);
}

function append(record) {
  log.push(record);
  if (log.length > 1000) log.shift();
  return record;
}

append({ room_id: "general", log_id: nextLogId(), title: "General" });

function send(ws, frame) {
  ws.send(JSON.stringify(frame));
}

function check(condition, message, code = -32602) {
  if (!condition) throw { code, message };
}

function availability() {
  return { latest_log_id: String(lastLogId), history_log_id: log[0].log_id };
}

function readHistory(params) {
  const limit = Math.min(params.limit ?? 50, 200);
  check(Number.isInteger(limit) && limit > 0, "limit must be a positive integer");
  check(["after", "before"].every(key => /^\d+$/.test(params[key] ?? "0")), "after and before must be decimal strings");
  const after = Number(params.after ?? 0);
  const before = Number(params.before ?? lastLogId);
  const matches = log.filter(record => {
    const logId = Number(record.log_id);
    return logId >= after && logId <= before;
  });
  const slice = "after" in params ? matches.slice(0, limit) : matches.slice(-limit);
  const result = {
    rooms: slice.filter(record => !record.message_id),
    messages: slice.filter(record => record.message_id),
    more: matches.length > limit,
    ...availability(),
  };
  if (slice.length) {
    result.first_log_id = slice[0].log_id;
    result.last_log_id = slice.at(-1).log_id;
  }
  return result;
}

function createMessage(you, params) {
  check(params.body !== undefined, "New message needs a body");
  check(params.body && typeof params.body === "object" && !Array.isArray(params.body), "body must be an object");
  check(!params.deleted, "New message cannot be deleted");
  check(params.body.text || params.body.embeds?.length, "New message needs text or embeds");
  const replyTo = params.reply_to?.message_id;
  // The new ID is minted below, so a known target can never be the message itself.
  if ("reply_to" in params) {
    check(typeof replyTo === "string" && replyTo !== "", "reply_to.message_id must be a non-empty string");
    check(log.some(record => record.message_id === replyTo), "reply_to refers to a message that is unknown or no longer kept");
  }

  const id = nextLogId();
  const message = {
    message_id: id, log_id: id, room_id: "general", from: { ...you },
    body: { format: "plain", ...params.body },
  };
  if ("reply_to" in params) message.reply_to = { message_id: replyTo };
  append(message);
  // Server.publish includes the sender; ws.publish would exclude it.
  server.publish("general", JSON.stringify({ method: "message", params: message }));
  return { message_id: id };
}

// Keep this synchronous: history reads, commits, and broadcasts must stay ordered.
function dispatch(ws, method, params) {
  if (method === "auth") {
    check(params.scheme === "guest", "Unsupported scheme", -32601);
    ws.data.you ??= { user_id: "guest_" + crypto.randomUUID() };
  }
  check(ws.data.you, "Authenticate first", -32001);
  if (method === "auth" || method === "me") {
    // "" clears the name and is kept, so clients see it cleared; profile
    // avatar and ext are declined. `you` is complete: user_id and name.
    if (typeof params.name === "string") {
      ws.data.you = { ...ws.data.you, name: params.name };
    }
    return { you: ws.data.you };
  }

  check(method === "message" || method === "history", "Unsupported method", -32601);
  check(method !== "message" || !("message_id" in params), "Editing is unsupported", -32601);
  check((params.room_id ?? "general") === "general", "Unknown room"); // The default room.
  return method === "history" ? readHistory(params) : createMessage(ws.data.you, params);
}

const server = Bun.serve({
  hostname: process.env.HOST ?? "127.0.0.1",
  port: Number(process.env.PORT ?? 8765),
  fetch(req, server) {
    if (server.upgrade(req, { data: {} })) return;
    return new Response("WebSocket required", { status: 426 });
  },
  websocket: {
    maxPayloadLength: 256 * 1024,
    closeOnBackpressureLimit: true, // Disconnect slow clients instead of dropping live records.
    open(ws) {
      send(ws, { method: "server", params: greeting });
    },
    message(ws, raw) {
      let frame;
      try {
        frame = JSON.parse(raw);
      } catch {
        return send(ws, { error: { code: -32700, message: "Invalid JSON" } });
      }
      // Errors for frames that are not requests carry no id (§1.1).
      if (!frame || typeof frame !== "object" || Array.isArray(frame) || typeof frame.method !== "string"
          || ("id" in frame && typeof frame.id !== "string")) {
        return send(ws, { error: { code: -32600, message: "Not a request or a notification" } });
      }
      try {
        const result = dispatch(ws, frame.method, frame.params ?? {});
        if ("id" in frame) send(ws, { id: frame.id, result });
        if (frame.method === "auth") ws.subscribe("general");
      } catch (error) {
        if (!error.code) return ws.close(1003, "Invalid frame");
        if (frame?.id !== undefined) send(ws, { id: frame.id, error });
      }
    },
  },
});
console.log(`Apron Chat listening on ws://${server.hostname}:${server.port}`);

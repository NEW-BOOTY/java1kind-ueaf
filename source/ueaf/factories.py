# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Factory implementations.

Modernized and functional (v0.2):
- JAXNexus   (Python, stdlib-only inference service) - rebuilt from the OpenAI package sample
- HackPulse  (Node, stdlib-only telemetry service)   - rebuilt from the Meta package samples
- LambdaLoom (Python, AWS Lambda handler package)    - modernized from the Amazon
  generator framework; the original Rust sample is superseded by the Python
  3.12 Lambda runtime (Rust toolchain absent; Python is a first-class Lambda
  runtime, so this factory is fully qualifiable in this environment)
- OracleForge (Java, JDK-stdlib HTTP service)        - modernized from the
  Oracle generator framework; generation always works, compile/test are
  gated on a real JDK (javac) and raise BlockedDependency with a structured
  diagnostic when it is absent — never a simulated success.

Build/test execution goes through ueaf.sandbox.run_preferred: genuinely
isolated (Linux namespaces) when available, bounded local otherwise, with
the mode recorded in every result. Remaining source factories stay
registered as discovered components with honest toolchain diagnostics.
"""
import pathlib
from .execution import run_bounded
from .sandbox import run_preferred
from .errors import ExecutionFailed, BlockedDependency
from . import toolchain

JAX_APP = '''# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""JAXNexus inference service (stdlib-only modernization of the OpenAI package sample).

Preserves the original sample's contract: /health and /infer over a float
list, with provider detection. Torch/JAX remain optional: when absent the
service reports cpu/fallback instead of failing - and says so.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

def infer(inputs):
    if not isinstance(inputs, list) or not all(isinstance(x, (int, float)) for x in inputs):
        raise ValueError("inputs must be a list of numbers")
    provider, has_torch, has_jax = "cpu", False, False
    try:
        import torch  # noqa: F401
        has_torch = True
    except Exception:
        pass
    try:
        import jax  # noqa: F401
        has_jax = True
    except Exception:
        pass
    return {"provider": provider, "has_torch": has_torch, "has_jax": has_jax,
            "sum": float(sum(inputs)), "count": len(inputs)}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"service": "jaxnexus-inference", "status": "ok"})
        else:
            self._send(404, {"error": "not found"})
    def do_POST(self):
        if self.path != "/infer":
            return self._send(404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._send(200, infer(body.get("inputs", [])))
        except Exception as e:  # noqa: BLE001
            self._send(400, {"error": str(e)})
    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    _server = HTTPServer(("127.0.0.1", 0), Handler)
    try:
        _server.serve_forever()
    finally:
        _server.server_close()
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
'''
JAX_TEST = '''# Copyright © 2025 Devin B. Royal. All Rights Reserved.
import json, threading, unittest, urllib.request
from http.server import HTTPServer
import app

class InferLogicTests(unittest.TestCase):
    def test_sum(self):
        r = app.infer([1.0, 2.0, 3.5])
        self.assertEqual(r["sum"], 6.5)
        self.assertEqual(r["count"], 3)
    def test_rejects_non_numbers(self):
        with self.assertRaises(ValueError):
            app.infer(["a", 1])
    def test_empty(self):
        self.assertEqual(app.infer([])["sum"], 0.0)

class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), app.Handler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        # shutdown() alone leaves the listening socket open (ResourceWarning:
        # unclosed socket) - server_close() is required. Fixed in v0.2.
        cls.server.shutdown()
        cls.server.server_close()
    def test_health(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health") as r:
            self.assertEqual(json.loads(r.read())["status"], "ok")
    def test_infer_endpoint(self):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/infer",
            data=json.dumps({"inputs": [10, 20]}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            self.assertEqual(json.loads(r.read())["sum"], 30.0)

if __name__ == "__main__":
    unittest.main()
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
'''
HACK_SERVER = '''// Copyright © 2025 Devin B. Royal. All Rights Reserved.
"use strict";
/* HackPulse telemetry service (stdlib-only modernization of the Meta package samples).
   /health and /telemetry: accepts metric events, returns count/avg/max per metric. */
const http = require("http");

function summarize(events) {
  const out = {};
  for (const e of events) {
    if (!e || typeof e.metric !== "string" || typeof e.value !== "number") {
      throw new Error("each event needs {metric: string, value: number}");
    }
    const s = out[e.metric] || (out[e.metric] = { count: 0, sum: 0, max: -Infinity });
    s.count += 1; s.sum += e.value; if (e.value > s.max) s.max = e.value;
  }
  for (const k of Object.keys(out)) { out[k].avg = out[k].sum / out[k].count; delete out[k].sum; }
  return out;
}

function createServer() {
  return http.createServer((req, res) => {
    const send = (code, obj) => {
      const data = JSON.stringify(obj);
      res.writeHead(code, { "Content-Type": "application/json", "Content-Length": Buffer.byteLength(data) });
      res.end(data);
    };
    if (req.method === "GET" && req.url === "/health") return send(200, { service: "hackpulse-telemetry", status: "ok" });
    if (req.method === "POST" && req.url === "/telemetry") {
      let body = "";
      req.on("data", (c) => { body += c; });
      req.on("end", () => {
        try { send(200, summarize(JSON.parse(body || "{}").events || [])); }
        catch (e) { send(400, { error: String(e.message || e) }); }
      });
      return;
    }
    return send(404, { error: "not found" });
  });
}

if (require.main === module) createServer().listen(0, "127.0.0.1");
module.exports = { summarize, createServer };
// Copyright © 2025 Devin B. Royal. All Rights Reserved.
'''
HACK_TEST = '''// Copyright © 2025 Devin B. Royal. All Rights Reserved.
"use strict";
const assert = require("assert");
const { summarize, createServer } = require("./server.js");

assert.deepStrictEqual(summarize([{ metric: "latency", value: 10 }, { metric: "latency", value: 30 }]),
  { latency: { count: 2, max: 30, avg: 20 } });
assert.throws(() => summarize([{ metric: "x" }]), /value/);

const server = createServer();
server.listen(0, "127.0.0.1", async () => {
  const port = server.address().port;
  const health = await (await fetch(`http://127.0.0.1:${port}/health`)).json();
  assert.strictEqual(health.status, "ok");
  const res = await fetch(`http://127.0.0.1:${port}/telemetry`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ events: [{ metric: "errors", value: 2 }, { metric: "errors", value: 4 }] }),
  });
  const body = await res.json();
  assert.strictEqual(body.errors.avg, 3);
  console.log("hackpulse tests: all passed");
  server.close();
});
// Copyright © 2025 Devin B. Royal. All Rights Reserved.
'''
def _write(dest, files):
    dest = pathlib.Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise ExecutionFailed(f"destination {dest} exists and is not empty")
    dest.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (dest/name).write_text(content)
    return dest

class JAXNexusFactory:
    id = "jaxnexus"; language = "python"
    def generate(self, dest):
        _write(dest, {"app.py": JAX_APP, "test_app.py": JAX_TEST,
                      "README.md": "# JAXNexus generated inference service\n\nGenerated by JAVA1KIND UEAF JAXNexus factory. Run: `python3 -m unittest -v`\n\nCopyright © 2025 Devin B. Royal. All Rights Reserved.\n"})
        return {"generated": sorted(p.name for p in pathlib.Path(dest).iterdir())}
    def build(self, dest):
        r = run_preferred(["python3", "-m", "py_compile", "app.py", "test_app.py"], cwd=dest, timeout=60, network="none")
        if not r["ok"]: raise ExecutionFailed(f"jaxnexus build failed: {r['stderr']}")
        return {"build": "py_compile ok", "execution": r["isolation"]}
    def test(self, dest):
        r = run_preferred(["python3", "-m", "unittest", "-v"], cwd=dest, timeout=120, network="loopback")
        if not r["ok"]: raise ExecutionFailed(f"jaxnexus tests failed: {r['stderr'][-2000:]}")
        return {"tests": "unittest ok", "detail": r["stderr"].strip().splitlines()[-1] if r["stderr"] else "", "execution": r["isolation"]}

class HackPulseFactory:
    id = "hackpulse"; language = "javascript"
    def generate(self, dest):
        _write(dest, {"server.js": HACK_SERVER, "test.js": HACK_TEST,
                      "README.md": "# HackPulse generated telemetry service\n\nGenerated by JAVA1KIND UEAF HackPulse factory. Run: `node test.js`\n\nCopyright © 2025 Devin B. Royal. All Rights Reserved.\n"})
        return {"generated": sorted(p.name for p in pathlib.Path(dest).iterdir())}
    def build(self, dest):
        r = run_preferred(["node", "--check", "server.js"], cwd=dest, timeout=60, network="none")
        if not r["ok"]: raise ExecutionFailed(f"hackpulse build failed: {r['stderr']}")
        return {"build": "node --check ok", "execution": r["isolation"]}
    def test(self, dest):
        r = run_preferred(["node", "test.js"], cwd=dest, timeout=60, network="loopback")
        if not r["ok"]: raise ExecutionFailed(f"hackpulse tests failed: {r['stdout']} {r['stderr']}")
        return {"tests": "node tests ok", "detail": r["stdout"].strip(), "execution": r["isolation"]}

LAMBDA_HANDLER = '''# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""LambdaLoom generated AWS Lambda handler (Python 3.12 runtime, stdlib only).

Modernization of the Amazon generator framework sample. The handler speaks
the API Gateway proxy contract: event in, {statusCode, headers, body} out.
Actions (event["action"] or JSON body field "action"):
  health -> {"service": "lambdaloom-handler", "status": "ok"}
  sum    -> {"sum": <sum of event["numbers"]>, "count": n}
  echo   -> {"echo": event["message"]}
Unknown actions and malformed input return 400 with an error body - never a
bare exception leaking a traceback to the caller.
"""
import json


def _response(code, obj):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(obj)}


def _payload(event):
    if not isinstance(event, dict):
        raise ValueError("event must be an object")
    body = event.get("body")
    if isinstance(body, str) and body:
        parsed = json.loads(body)
        if not isinstance(parsed, dict):
            raise ValueError("JSON body must be an object")
        return parsed
    return event


def lambda_handler(event, context=None):
    try:
        payload = _payload(event or {})
        action = payload.get("action", "health")
        if action == "health":
            return _response(200, {"service": "lambdaloom-handler", "status": "ok"})
        if action == "sum":
            numbers = payload.get("numbers", [])
            if not isinstance(numbers, list) or not all(isinstance(x, (int, float)) for x in numbers):
                raise ValueError("numbers must be a list of numbers")
            return _response(200, {"sum": float(sum(numbers)), "count": len(numbers)})
        if action == "echo":
            if "message" not in payload:
                raise ValueError("echo requires a message field")
            return _response(200, {"echo": payload["message"]})
        return _response(400, {"error": f"unknown action: {action}"})
    except Exception as e:  # noqa: BLE001 - contract: errors are JSON bodies
        return _response(400, {"error": str(e)})
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
'''
LAMBDA_LOCAL = '''# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Local development server for the LambdaLoom handler (stdlib only).

POST /invoke with a JSON event -> the handler's proxy response, unwrapped.
GET  /health -> the handler's health action. This is a local dev shim, NOT
an AWS emulator; deployment uses template.yaml on the real Lambda service.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
import handler


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self._send(handler.lambda_handler({"action": "health"}))
        else:
            self._send({"statusCode": 404, "body": json.dumps({"error": "not found"})})

    def do_POST(self):
        if self.path != "/invoke":
            return self._send({"statusCode": 404, "body": json.dumps({"error": "not found"})})
        try:
            event = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._send(handler.lambda_handler(event))
        except Exception as e:  # noqa: BLE001
            self._send({"statusCode": 400, "body": json.dumps({"error": str(e)})})

    def _send(self, proxy_response):
        data = proxy_response.get("body", "").encode()
        self.send_response(proxy_response.get("statusCode", 200))
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    _server = HTTPServer(("127.0.0.1", 3000), Handler)
    try:
        _server.serve_forever()
    finally:
        _server.server_close()
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
'''
LAMBDA_TEST = '''# Copyright © 2026 Devin B. Royal. All Rights Reserved.
import json, threading, unittest, urllib.request
from http.server import HTTPServer
import handler, local_server


def body(resp):
    return json.loads(resp["body"])


class HandlerTests(unittest.TestCase):
    def test_health(self):
        r = handler.lambda_handler({"action": "health"})
        self.assertEqual(r["statusCode"], 200)
        self.assertEqual(body(r)["status"], "ok")

    def test_sum(self):
        r = handler.lambda_handler({"action": "sum", "numbers": [1, 2.5, 3]})
        self.assertEqual(body(r)["sum"], 6.5)
        self.assertEqual(body(r)["count"], 3)

    def test_sum_via_api_gateway_body(self):
        r = handler.lambda_handler({"body": json.dumps({"action": "sum", "numbers": [10, 5]})})
        self.assertEqual(body(r)["sum"], 15.0)

    def test_unknown_action_is_400(self):
        self.assertEqual(handler.lambda_handler({"action": "nope"})["statusCode"], 400)

    def test_bad_numbers_rejected(self):
        self.assertEqual(handler.lambda_handler({"action": "sum", "numbers": ["a"]})["statusCode"], 400)


class LocalServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), local_server.Handler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_health_endpoint(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health") as r:
            self.assertEqual(json.loads(r.read())["status"], "ok")

    def test_invoke_endpoint(self):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/invoke",
            data=json.dumps({"action": "echo", "message": "hi"}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            self.assertEqual(json.loads(r.read())["echo"], "hi")


if __name__ == "__main__":
    unittest.main()
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
'''
LAMBDA_TEMPLATE = """# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# SAM deployment template for the LambdaLoom generated handler.
# Delivered as a template only - nothing is deployed by the factory.
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: LambdaLoom generated function (JAVA1KIND UEAF)
Resources:
  HandlerFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: handler.lambda_handler
      Runtime: python3.12
      CodeUri: .
      Events:
        Invoke:
          Type: Api
          Properties:
            Path: /invoke
            Method: post
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""

class LambdaLoomFactory:
    id = "lambdaloom"; language = "python"
    def generate(self, dest):
        _write(dest, {"handler.py": LAMBDA_HANDLER, "local_server.py": LAMBDA_LOCAL,
                      "test_handler.py": LAMBDA_TEST, "template.yaml": LAMBDA_TEMPLATE,
                      "README.md": "# LambdaLoom generated Lambda package\n\nGenerated by JAVA1KIND UEAF LambdaLoom factory. Local: `python3 -m unittest -v`; dev server: `python3 local_server.py`. Deploy: SAM template.yaml (not deployed by the factory).\n\nCopyright © 2026 Devin B. Royal. All Rights Reserved.\n"})
        return {"generated": sorted(p.name for p in pathlib.Path(dest).iterdir())}
    def build(self, dest):
        r = run_preferred(["python3", "-m", "py_compile", "handler.py", "local_server.py", "test_handler.py"], cwd=dest, timeout=60, network="none")
        if not r["ok"]: raise ExecutionFailed(f"lambdaloom build failed: {r['stderr']}")
        return {"build": "py_compile ok", "execution": r["isolation"]}
    def test(self, dest):
        r = run_preferred(["python3", "-m", "unittest", "-v"], cwd=dest, timeout=120, network="loopback")
        if not r["ok"]: raise ExecutionFailed(f"lambdaloom tests failed: {r['stderr'][-2000:]}")
        return {"tests": "unittest ok", "detail": r["stderr"].strip().splitlines()[-1] if r["stderr"] else "", "execution": r["isolation"]}

ORACLE_APP = '''// Copyright © 2026 Devin B. Royal. All Rights Reserved.
package com.java1kind.oracleforge;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** OracleForge records service (JDK stdlib only - no external dependencies).
 *  GET /health  -> {"service":"oracleforge-records","status":"ok"}
 *  GET /records -> {"records":[...],"count":n}
 *  POST /records (plain-text body) -> 201 {"added":"...","count":n} */
public class App {

    static final class Store {
        private final List<String> records = new ArrayList<>();
        synchronized void add(String record) { records.add(record); }
        synchronized List<String> list() { return new ArrayList<>(records); }
        synchronized int size() { return records.size(); }
    }

    static String esc(String s) {
        return s.replace("\\\\", "\\\\\\\\").replace("\\"", "\\\\\\"");
    }

    static void send(HttpExchange ex, int code, String body) throws IOException {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", "application/json");
        ex.sendResponseHeaders(code, data.length);
        try (OutputStream os = ex.getResponseBody()) { os.write(data); }
    }

    public static HttpServer start(int port, Store store) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", port), 0);
        server.createContext("/health", ex ->
            send(ex, 200, "{\\"service\\":\\"oracleforge-records\\",\\"status\\":\\"ok\\"}"));
        server.createContext("/records", ex -> {
            if ("GET".equals(ex.getRequestMethod())) {
                StringBuilder sb = new StringBuilder("{\\"records\\":[");
                List<String> rs = store.list();
                for (int i = 0; i < rs.size(); i++) {
                    if (i > 0) sb.append(",");
                    sb.append("\\"").append(esc(rs.get(i))).append("\\"");
                }
                sb.append("],\\"count\\":").append(rs.size()).append("}");
                send(ex, 200, sb.toString());
            } else if ("POST".equals(ex.getRequestMethod())) {
                String body = new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8).trim();
                if (body.isEmpty()) { send(ex, 400, "{\\"error\\":\\"empty record\\"}"); return; }
                store.add(body);
                send(ex, 201, "{\\"added\\":\\"" + esc(body) + "\\",\\"count\\":" + store.size() + "}");
            } else {
                send(ex, 405, "{\\"error\\":\\"method not allowed\\"}");
            }
        });
        server.start();
        return server;
    }

    public static void main(String[] args) throws Exception {
        int port = args.length > 0 ? Integer.parseInt(args[0]) : 8080;
        start(port, new Store());
        System.out.println("oracleforge-records listening on 127.0.0.1:" + port);
        Thread.currentThread().join();
    }
}
// Copyright © 2026 Devin B. Royal. All Rights Reserved.
'''
ORACLE_TEST = '''// Copyright © 2026 Devin B. Royal. All Rights Reserved.
package com.java1kind.oracleforge;

import com.sun.net.httpserver.HttpServer;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

/** Dependency-free test runner: plain assertions from main(). */
public class TestApp {
    static void check(boolean cond, String what) {
        if (!cond) throw new AssertionError("FAILED: " + what);
        System.out.println("ok - " + what);
    }

    public static void main(String[] args) throws Exception {
        App.Store store = new App.Store();
        store.add("alpha"); store.add("beta");
        check(store.size() == 2, "store size");
        check(store.list().get(0).equals("alpha"), "store order");

        HttpServer server = App.start(0, store);
        try {
            int port = server.getAddress().getPort();
            HttpClient client = HttpClient.newHttpClient();
            HttpResponse<String> health = client.send(
                HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/health")).build(),
                HttpResponse.BodyHandlers.ofString());
            check(health.statusCode() == 200 && health.body().contains("\\"ok\\""), "health endpoint");
            HttpResponse<String> post = client.send(
                HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/records"))
                    .POST(HttpRequest.BodyPublishers.ofString("gamma")).build(),
                HttpResponse.BodyHandlers.ofString());
            check(post.statusCode() == 201, "post record");
            HttpResponse<String> list = client.send(
                HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/records")).build(),
                HttpResponse.BodyHandlers.ofString());
            check(list.body().contains("\\"gamma\\"") && list.body().contains("\\"count\\":3"), "list records");
        } finally {
            server.stop(0);
        }
        System.out.println("oracleforge tests: all passed");
    }
}
// Copyright © 2026 Devin B. Royal. All Rights Reserved.
'''
def _java_literal_problems(text, rel):
    """Lexical scan of generated Java source: every string/char literal
    must terminate on its line, and a backslash may never appear outside
    a literal or comment (javac reports that as 'illegal character').
    Catches template-escaping defects on hosts without a JDK. This is a
    lexical sanity check, not a compilation claim."""
    problems = []
    in_block = False
    for lineno, line in enumerate(text.splitlines(), 1):
        in_str = in_char = False
        esc = False
        i = 0
        while i < len(line):
            c = line[i]
            nxt = line[i + 1] if i + 1 < len(line) else ""
            if in_block:
                if c == "*" and nxt == "/":
                    in_block = False; i += 2; continue
                i += 1; continue
            if in_str or in_char:
                if esc: esc = False
                elif c == "\\": esc = True
                elif in_str and c == '"': in_str = False
                elif in_char and c == "'": in_char = False
                i += 1; continue
            if c == "/" and nxt == "/": break
            if c == "/" and nxt == "*": in_block = True; i += 2; continue
            if c == "\\":
                problems.append(f"{rel}:{lineno}: backslash outside string literal")
            elif c == '"': in_str = True
            elif c == "'": in_char = True
            i += 1
        if in_str: problems.append(f"{rel}:{lineno}: unterminated string literal")
        if in_char: problems.append(f"{rel}:{lineno}: unterminated char literal")
    return problems

ORACLE_APP_PATH = "src/main/java/com/java1kind/oracleforge/App.java"
ORACLE_TEST_PATH = "src/test/java/com/java1kind/oracleforge/TestApp.java"

class OracleForgeFactory:
    id = "oracleforge"; language = "java"
    def generate(self, dest):
        dest = pathlib.Path(dest)
        if dest.exists() and any(dest.iterdir()):
            raise ExecutionFailed(f"destination {dest} exists and is not empty")
        (dest / pathlib.Path(ORACLE_APP_PATH).parent).mkdir(parents=True, exist_ok=True)
        (dest / pathlib.Path(ORACLE_TEST_PATH).parent).mkdir(parents=True, exist_ok=True)
        (dest / ORACLE_APP_PATH).write_text(ORACLE_APP)
        (dest / ORACLE_TEST_PATH).write_text(ORACLE_TEST)
        (dest / "build.sh").write_text("#!/bin/sh\n# Copyright © 2026 Devin B. Royal. All Rights Reserved.\nset -e\njavac -d out " + ORACLE_APP_PATH + " " + ORACLE_TEST_PATH + "\njava -cp out com.java1kind.oracleforge.TestApp\n")
        (dest / "README.md").write_text("# OracleForge generated records service\n\nGenerated by JAVA1KIND UEAF OracleForge factory. Requires a JDK (javac) - JDK stdlib only, no external dependencies. Build+test: `sh build.sh`.\n\nCopyright © 2026 Devin B. Royal. All Rights Reserved.\n")
        return {"generated": sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file())}
    def validate_source(self, dest):
        """Structural validation of the generated Java source. This is NOT a
        compilation claim - it exists so the generated project is checked
        even on hosts without a JDK."""
        problems = []
        for rel in (ORACLE_APP_PATH, ORACLE_TEST_PATH):
            p = pathlib.Path(dest) / rel
            if not p.exists():
                problems.append(f"missing {rel}"); continue
            text = p.read_text()
            if text.count("{") != text.count("}"):
                problems.append(f"{rel}: unbalanced braces")
            problems.extend(_java_literal_problems(text, rel))
            for token in ("package com.java1kind.oracleforge;",):
                if token not in text:
                    problems.append(f"{rel}: missing {token!r}")
        app_text = (pathlib.Path(dest) / ORACLE_APP_PATH).read_text() if (pathlib.Path(dest) / ORACLE_APP_PATH).exists() else ""
        for token in ("class App", "HttpServer", "/health", "/records"):
            if token not in app_text:
                problems.append(f"App.java: missing {token!r}")
        return problems
    def _require_jdk(self):
        d = toolchain.detect("java")
        if d["status"] != "READY":
            raise BlockedDependency(
                "OracleForge compile/test blocked: " + toolchain.diagnostic_text("java").replace("\n", "; "))
        return d
    def build(self, dest):
        self._require_jdk()
        r = run_preferred(["javac", "-d", "out", ORACLE_APP_PATH, ORACLE_TEST_PATH], cwd=dest, timeout=120, network="none")
        if not r["ok"]: raise ExecutionFailed(f"oracleforge build failed: {r['stderr']}")
        return {"build": "javac ok", "execution": r["isolation"]}
    def test(self, dest):
        self._require_jdk()
        r = run_preferred(["java", "-cp", "out", "com.java1kind.oracleforge.TestApp"], cwd=dest, timeout=120, network="loopback")
        if not r["ok"]: raise ExecutionFailed(f"oracleforge tests failed: {r['stdout']} {r['stderr']}")
        return {"tests": "java tests ok", "detail": r["stdout"].strip().splitlines()[-1] if r["stdout"] else "", "execution": r["isolation"]}

FACTORIES = {"jaxnexus": JAXNexusFactory(), "hackpulse": HackPulseFactory(),
             "lambdaloom": LambdaLoomFactory(), "oracleforge": OracleForgeFactory()}
# Copyright © 2025 Devin B. Royal. All Rights Reserved.

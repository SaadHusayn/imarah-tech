import { describe, expect, it } from "vitest";

import { ApiError, unwrap } from "@/lib/api/client";

describe("unwrap", () => {
  it("returns data on success", () => {
    const res = new Response(null, { status: 200 });
    expect(unwrap({ data: { ok: 1 }, response: res })).toEqual({ ok: 1 });
  });

  it("throws ApiError with server code/message", () => {
    const res = new Response(null, { status: 409 });
    const error = { error: { code: "EMAIL_TAKEN", message: "Email is already registered" } };
    try {
      unwrap({ error, response: res });
      expect.unreachable();
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      expect((e as ApiError).status).toBe(409);
      expect((e as ApiError).code).toBe("EMAIL_TAKEN");
    }
  });
});

describe("ApiError.fieldErrors", () => {
  it("maps 422 details to field names", () => {
    const err = new ApiError(422, "VALIDATION_ERROR", "Request validation failed", {
      errors: [{ loc: ["body", "password"], msg: "Value error, Password must contain a digit" }],
    });
    expect(err.fieldErrors()).toEqual({ password: "Password must contain a digit" });
  });
});

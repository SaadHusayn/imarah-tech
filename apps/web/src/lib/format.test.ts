import { describe, expect, it } from "vitest";

import { formatDate, formatMoney, initials } from "@/lib/format";
import { t } from "@/lib/i18n";
import { passwordSchema } from "@/lib/validation";

describe("formatMoney", () => {
  it("formats PKR with Rs prefix and grouping", () => {
    expect(formatMoney("25000.00")).toBe("Rs 25,000");
    expect(formatMoney(1234.5)).toBe("Rs 1,234.50");
  });
  it("handles empty values", () => {
    expect(formatMoney(null)).toBe("—");
    expect(formatMoney("abc")).toBe("—");
  });
});

describe("formatDate", () => {
  it("does not shift plain calendar dates", () => {
    expect(formatDate("2026-11-17")).toBe("17 Nov 2026");
  });
  it("renders timestamps in the org timezone", () => {
    // 20:30 UTC on 16 Nov = 01:30 on 17 Nov in Karachi (UTC+5)
    expect(formatDate("2026-11-16T20:30:00Z", "Asia/Karachi")).toBe("17 Nov 2026");
    expect(formatDate("2026-11-16T20:30:00Z", "UTC")).toBe("16 Nov 2026");
  });
});

describe("initials", () => {
  it("takes first letters of first two words", () => {
    expect(initials("saad hussain khan")).toBe("SH");
  });
});

describe("i18n", () => {
  it("resolves nested keys", () => {
    expect(t("roles.site_manager")).toBe("Site manager");
  });
});

describe("passwordSchema (mirrors backend)", () => {
  it.each([
    ["Passw0rd", true],
    ["short1", false],
    ["allletters", false],
    ["12345678", false],
  ])("%s → %s", (pwd, ok) => {
    expect(passwordSchema.safeParse(pwd).success).toBe(ok);
  });
});

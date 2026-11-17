import { z } from "zod";

/** Mirrors backend validate_password_strength (apps/api/app/modules/users/schemas.py). */
export const passwordSchema = z
  .string()
  .min(8, "At least 8 characters")
  .max(128, "At most 128 characters")
  .regex(/[A-Za-z]/, "Must contain a letter")
  .regex(/\d/, "Must contain a digit");

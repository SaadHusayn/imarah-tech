import * as React from "react";
import { ChevronDownIcon } from "lucide-react";

import { cn } from "@/lib/utils";

/** Native <select> styled like shadcn inputs: best mobile UX for site screens. */
export const NativeSelect = React.forwardRef<HTMLSelectElement, React.ComponentProps<"select">>(
  function NativeSelect({ className, children, ...props }, ref) {
    return (
      <div className="relative">
        <select
          ref={ref}
          data-slot="native-select"
          className={cn(
            "border-input h-8 w-full min-w-0 appearance-none rounded-lg border bg-transparent py-1 pr-8 pl-2.5 text-base outline-none transition-colors md:text-sm",
            "focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-3",
            "disabled:cursor-not-allowed disabled:opacity-50 dark:bg-input/30",
            "aria-invalid:border-destructive aria-invalid:ring-destructive/20 aria-invalid:ring-3",
            className,
          )}
          {...props}
        >
          {children}
        </select>
        <ChevronDownIcon className="text-muted-foreground pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2" />
      </div>
    );
  },
);

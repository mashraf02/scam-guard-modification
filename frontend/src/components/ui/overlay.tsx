import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as Dropdown from "@radix-ui/react-dropdown-menu";
import { X } from "lucide-react";
import * as React from "react";
import { cn } from "@/lib/utils";

export const Dialog = DialogPrimitive.Root;
export const DialogTrigger = DialogPrimitive.Trigger;
export const DialogClose = DialogPrimitive.Close;

export function DialogContent({ title, description, children, className, side }: {
  title: string; description?: string; children: React.ReactNode; className?: string; side?: "right";
}) {
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[2px] data-[state=open]:animate-in" />
      <DialogPrimitive.Content
        className={cn(
          "fixed z-50 border border-border bg-surface shadow-2xl focus:outline-none",
          side === "right"
            ? "inset-y-0 right-0 w-[min(92vw,380px)] p-5"
            : "left-1/2 top-1/2 max-h-[88vh] w-[min(94vw,560px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-sg-lg p-6",
          className,
        )}>
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <DialogPrimitive.Title className="text-base font-semibold">{title}</DialogPrimitive.Title>
            {description && <DialogPrimitive.Description className="mt-1 text-sm text-muted">{description}</DialogPrimitive.Description>}
          </div>
          <DialogPrimitive.Close className="rounded-sg p-1 text-muted hover:bg-surface-2 hover:text-foreground" aria-label="Close">
            <X className="size-4" />
          </DialogPrimitive.Close>
        </div>
        {children}
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  );
}

export const Menu = Dropdown.Root;
export const MenuTrigger = Dropdown.Trigger;
export function MenuContent({ children, align = "end", className }: { children: React.ReactNode; align?: "start" | "end"; className?: string }) {
  return (
    <Dropdown.Portal>
      <Dropdown.Content align={align} sideOffset={8}
        className={cn("z-50 min-w-52 rounded-sg border border-border bg-surface p-1 shadow-xl", className)}>
        {children}
      </Dropdown.Content>
    </Dropdown.Portal>
  );
}
export const MenuItem = React.forwardRef<HTMLDivElement, Dropdown.DropdownMenuItemProps>(({ className, ...p }, ref) => (
  <Dropdown.Item ref={ref}
    className={cn("flex cursor-pointer select-none items-center gap-2.5 rounded-[calc(var(--sg-radius)*0.7)] px-2.5 py-2 text-sm text-foreground outline-none data-[highlighted]:bg-surface-2 [&_svg]:size-4 [&_svg]:text-muted", className)}
    {...p} />
));
MenuItem.displayName = "MenuItem";
export const MenuLabel = ({ children }: { children: React.ReactNode }) => (
  <Dropdown.Label className="px-2.5 pb-1 pt-2 eyebrow">{children}</Dropdown.Label>
);
export const MenuSeparator = () => <Dropdown.Separator className="my-1 h-px bg-border" />;

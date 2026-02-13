import { ChevronDown } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";

interface CollapsibleCardProps {
  /** Card heading text or ReactNode */
  title: React.ReactNode;
  children: React.ReactNode;
  /** Extra className applied to the CardContent wrapper */
  contentClassName?: string;
  /** Whether the section starts expanded (default: true) */
  defaultOpen?: boolean;
}

/**
 * Reusable collapsible card with a chevron toggle in the header.
 */
export function CollapsibleCard({
  title,
  children,
  contentClassName,
  defaultOpen = true,
}: CollapsibleCardProps) {
  return (
    <Collapsible defaultOpen={defaultOpen}>
      <Card>
        <CollapsibleTrigger asChild>
          <CardHeader className="group cursor-pointer select-none hover:bg-muted/50 transition-colors">
            <CardTitle className="flex items-center justify-between">
              {title}
              <ChevronDown className="h-5 w-5 text-muted-foreground transition-transform duration-200 group-data-[state=closed]:-rotate-90" />
            </CardTitle>
          </CardHeader>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <CardContent className={contentClassName}>{children}</CardContent>
        </CollapsibleContent>
      </Card>
    </Collapsible>
  );
}

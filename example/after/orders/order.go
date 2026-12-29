package orders

import (
	"fmt"
	"strings"
)

// Order is what to make and where it goes. It knows nothing about payment.
type Order struct {
	ID    string
	Table int
	Items []Item
	Notes string
}

type Item struct {
	Name  string
	Cents int
	Count int
}

// TicketPrinter prints kitchen tickets.
type TicketPrinter interface {
	PrintTicket(text string) error
}

func (o Order) Subtotal() int {
	sum := 0
	for _, item := range o.Items {
		sum += item.Cents * item.Count
	}
	return sum
}

// Ticket is the text the kitchen cooks from.
func (o Order) Ticket() string {
	var b strings.Builder
	fmt.Fprintf(&b, "Table %d\n", o.Table)
	for _, item := range o.Items {
		fmt.Fprintf(&b, "%d x %s\n", item.Count, item.Name)
	}
	if o.Notes != "" {
		fmt.Fprintf(&b, "Note: %s\n", o.Notes)
	}
	return b.String()
}

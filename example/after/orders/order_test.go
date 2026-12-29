package orders

import (
	"strings"
	"testing"
)

func lunch() Order {
	return Order{
		ID:    "A1",
		Table: 4,
		Items: []Item{{Name: "Soup", Cents: 600, Count: 2}},
		Notes: "no salt",
	}
}

func TestTicketShowsNotes(t *testing.T) {
	if got := lunch().Ticket(); !strings.Contains(got, "Note: no salt") {
		t.Fatalf("ticket = %q", got)
	}
}

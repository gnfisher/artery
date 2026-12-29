package orders

import (
	"errors"
	"strings"
	"testing"
	"time"
)

var noon = time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)

type till struct{ charged, refunded int }

func (t *till) Charge(_ Card, cents int) error { t.charged += cents; return nil }
func (t *till) Refund(_ Card, cents int) error { t.refunded += cents; return nil }
func (t *till) PrintTicket(string) error       { return nil }

func lunch() Order {
	return Order{
		ID:      "A1",
		Table:   4,
		Items:   []Item{{Name: "Soup", Cents: 600, Count: 2}},
		Notes:   "no salt",
		Card:    Card{Number: "4000123412341234", Expires: noon.AddDate(1, 0, 0)},
		TipRate: 10,
	}
}

func TestPayChargesOnce(t *testing.T) {
	order, till := lunch(), &till{}
	if err := order.Pay(till, noon); err != nil {
		t.Fatal(err)
	}
	if err := order.Pay(till, noon); !errors.Is(err, ErrAlreadyPaid) {
		t.Fatalf("second Pay = %v, want ErrAlreadyPaid", err)
	}
	if till.charged != 1320 {
		t.Fatalf("charged %d, want 1320", till.charged)
	}
}

func TestRefundWindow(t *testing.T) {
	order, till := lunch(), &till{}
	if err := order.Pay(till, noon); err != nil {
		t.Fatal(err)
	}
	if err := order.Refund(till, noon.AddDate(0, 0, 15)); !errors.Is(err, ErrRefundLate) {
		t.Fatalf("late Refund = %v, want ErrRefundLate", err)
	}
}

func TestTicketShowsNotes(t *testing.T) {
	if got := lunch().Ticket(); !strings.Contains(got, "Note: no salt") {
		t.Fatalf("ticket = %q", got)
	}
}

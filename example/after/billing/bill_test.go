package billing

import (
	"errors"
	"strings"
	"testing"
	"time"

	"example.com/cafe/orders"
)

var noon = time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)

type till struct{ charged, refunded int }

func (t *till) Charge(_ Card, cents int) error { t.charged += cents; return nil }
func (t *till) Refund(_ Card, cents int) error { t.refunded += cents; return nil }

func lunch() Bill {
	return Bill{
		Order:   orders.Order{ID: "A1", Items: []orders.Item{{Name: "Soup", Cents: 600, Count: 2}}},
		Card:    Card{Number: "4000123412341234", Expires: noon.AddDate(1, 0, 0)},
		TipRate: 10,
	}
}

func TestPayChargesOnce(t *testing.T) {
	bill, till := lunch(), &till{}
	if err := bill.Pay(till, noon); err != nil {
		t.Fatal(err)
	}
	if err := bill.Pay(till, noon); !errors.Is(err, ErrAlreadyPaid) {
		t.Fatalf("second Pay = %v, want ErrAlreadyPaid", err)
	}
	if till.charged != 1320 {
		t.Fatalf("charged %d, want 1320", till.charged)
	}
}

func TestRefundWindow(t *testing.T) {
	bill, till := lunch(), &till{}
	if err := bill.Pay(till, noon); err != nil {
		t.Fatal(err)
	}
	if err := bill.Refund(till, noon.AddDate(0, 0, 15)); !errors.Is(err, ErrRefundLate) {
		t.Fatalf("late Refund = %v, want ErrRefundLate", err)
	}
}

func TestReceiptHidesCardNumber(t *testing.T) {
	if got := lunch().Receipt(); strings.Contains(got, "400012341234") || !strings.Contains(got, "**** 1234") {
		t.Fatalf("receipt = %q", got)
	}
}

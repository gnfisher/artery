package orders

import (
	"errors"
	"fmt"
	"strings"
	"time"
)

var (
	ErrAlreadyPaid = errors.New("order is already paid")
	ErrNotPaid     = errors.New("order is not paid")
	ErrRefundLate  = errors.New("refund window has closed")
)

const refundWindow = 14 * 24 * time.Hour

// Order is one sale: what to make, where it goes and how it is paid for.
type Order struct {
	ID       string
	Table    int
	Items    []Item
	Notes    string
	Card     Card
	TipRate  int
	Discount int
	PaidAt   time.Time
}

type Item struct {
	Name  string
	Cents int
	Count int
}

var ErrCardExpired = errors.New("card has expired")

// Card is the customer's payment card.
type Card struct {
	Holder  string
	Number  string
	Expires time.Time
}

// Terminal is the till: it takes payment and prints kitchen tickets.
type Terminal interface {
	Charge(card Card, cents int) error
	Refund(card Card, cents int) error
	PrintTicket(text string) error
}

func (o Order) Subtotal() int {
	sum := 0
	for _, item := range o.Items {
		sum += item.Cents * item.Count
	}
	return sum
}

// Total is what the customer pays, in cents.
func (o Order) Total() int {
	subtotal := o.Subtotal()
	discount := subtotal * o.Discount / 100
	tip := subtotal * o.TipRate / 100
	return subtotal - discount + tip
}

// Pay charges the card once.
func (o *Order) Pay(t Terminal, now time.Time) error {
	if !o.PaidAt.IsZero() {
		return ErrAlreadyPaid
	}
	if now.After(o.Card.Expires) {
		return ErrCardExpired
	}
	if err := t.Charge(o.Card, o.Total()); err != nil {
		return fmt.Errorf("charge order %s: %w", o.ID, err)
	}
	o.PaidAt = now
	return nil
}

// Refund returns the full amount within the refund window.
func (o *Order) Refund(t Terminal, now time.Time) error {
	if o.PaidAt.IsZero() {
		return ErrNotPaid
	}
	if now.Sub(o.PaidAt) > refundWindow {
		return ErrRefundLate
	}
	if err := t.Refund(o.Card, o.Total()); err != nil {
		return fmt.Errorf("refund order %s: %w", o.ID, err)
	}
	o.PaidAt = time.Time{}
	return nil
}

// Receipt is the text handed to the customer.
func (o Order) Receipt() string {
	var out strings.Builder
	fmt.Fprintf(&out, "Order %s\n", o.ID)
	for _, item := range o.Items {
		fmt.Fprintf(&out, "%d x %s\n", item.Count, item.Name)
	}
	fmt.Fprintf(&out, "Total %d.%02d\n", o.Total()/100, o.Total()%100)
	fmt.Fprintf(&out, "Card %s\n", o.Card.Number)
	return out.String()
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

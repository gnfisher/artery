package billing

import (
	"errors"
	"fmt"
	"strings"
	"time"

	"example.com/cafe/orders"
)

var (
	ErrAlreadyPaid = errors.New("order is already paid")
	ErrNotPaid     = errors.New("order is not paid")
	ErrRefundLate  = errors.New("refund window has closed")
)

const refundWindow = 14 * 24 * time.Hour

// Bill is an order plus how it is paid for.
type Bill struct {
	orders.Order
	Card     Card
	TipRate  int
	Discount int
	PaidAt   time.Time
}

// Charger moves money to and from a card.
type Charger interface {
	Charge(card Card, cents int) error
	Refund(card Card, cents int) error
}

// Total is what the customer pays, in cents.
func (b Bill) Total() int {
	subtotal := b.Subtotal()
	discount := subtotal * b.Discount / 100
	tip := (subtotal - discount) * b.TipRate / 100
	return subtotal - discount + tip
}

// Pay charges the card once.
func (b *Bill) Pay(c Charger, now time.Time) error {
	if !b.PaidAt.IsZero() {
		return ErrAlreadyPaid
	}
	if now.After(b.Card.Expires) {
		return ErrCardExpired
	}
	if err := c.Charge(b.Card, b.Total()); err != nil {
		return fmt.Errorf("charge order %s: %w", b.ID, err)
	}
	b.PaidAt = now
	return nil
}

// Refund returns the full amount within the refund window.
func (b *Bill) Refund(c Charger, now time.Time) error {
	if b.PaidAt.IsZero() {
		return ErrNotPaid
	}
	if now.Sub(b.PaidAt) > refundWindow {
		return ErrRefundLate
	}
	if err := c.Refund(b.Card, b.Total()); err != nil {
		return fmt.Errorf("refund order %s: %w", b.ID, err)
	}
	b.PaidAt = time.Time{}
	return nil
}

// Receipt is the text handed to the customer.
func (b Bill) Receipt() string {
	var out strings.Builder
	fmt.Fprintf(&out, "Order %s\n", b.ID)
	for _, item := range b.Items {
		fmt.Fprintf(&out, "%d x %s\n", item.Count, item.Name)
	}
	fmt.Fprintf(&out, "Total %d.%02d\n", b.Total()/100, b.Total()%100)
	fmt.Fprintf(&out, "Card %s\n", b.Card.Masked())
	return out.String()
}

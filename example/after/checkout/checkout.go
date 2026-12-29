package checkout

import (
	"errors"
	"fmt"
	"time"

	"example.com/cafe/billing"
	"example.com/cafe/orders"
)

// Book remembers finished orders.
type Book interface {
	Save(bill billing.Bill) error
}

// Checkout takes an order from the counter to the kitchen.
type Checkout struct {
	charger billing.Charger
	printer orders.TicketPrinter
	book    Book
}

func New(charger billing.Charger, printer orders.TicketPrinter, book Book) Checkout {
	return Checkout{charger: charger, printer: printer, book: book}
}

// Place takes payment, then tells the kitchen.
func (c Checkout) Place(bill *billing.Bill, now time.Time) error {
	if err := bill.Pay(c.charger, now); err != nil {
		return err
	}
	if c.printer == nil {
		return errors.New("no ticket printer")
	}
	if err := c.printer.PrintTicket(bill.Ticket()); err != nil {
		return fmt.Errorf("print ticket: %w", err)
	}
	return c.book.Save(*bill)
}

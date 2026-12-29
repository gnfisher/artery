package checkout

import (
	"fmt"
	"time"

	"example.com/cafe/orders"
)

// Book remembers finished orders.
type Book interface {
	Save(order orders.Order) error
}

// Checkout takes an order from the counter to the kitchen.
type Checkout struct {
	terminal orders.Terminal
	book     Book
}

func New(terminal orders.Terminal, book Book) Checkout {
	return Checkout{terminal: terminal, book: book}
}

// Place takes payment, then tells the kitchen.
func (c Checkout) Place(order *orders.Order, now time.Time) error {
	if err := order.Pay(c.terminal, now); err != nil {
		return err
	}
	if err := c.terminal.PrintTicket(order.Ticket()); err != nil {
		return fmt.Errorf("print ticket: %w", err)
	}
	return c.book.Save(*order)
}

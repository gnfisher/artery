package billing

import (
	"errors"
	"time"
)

var ErrCardExpired = errors.New("card has expired")

// Card is the customer's payment card.
type Card struct {
	Holder  string
	Number  string
	Expires time.Time
}

// Masked is safe to print. It keeps only the last four digits.
func (c Card) Masked() string {
	if len(c.Number) < 4 {
		return "****"
	}
	return "**** " + c.Number[len(c.Number)-4:]
}

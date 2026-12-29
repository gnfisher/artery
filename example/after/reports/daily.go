package reports

import "example.com/cafe/billing"

// Takings adds up a day's sales, in cents.
func Takings(sales []billing.Bill) int {
	sum := 0
	for _, sale := range sales {
		sum += sale.Total()
	}
	return sum
}

package reports

import "example.com/cafe/orders"

// Takings adds up a day's sales, in cents.
func Takings(sales []orders.Order) int {
	sum := 0
	for _, sale := range sales {
		sum += sale.Total()
	}
	return sum
}

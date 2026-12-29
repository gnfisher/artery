package loyalty

import "example.com/cafe/billing"

// Points gives one point for each whole unit of currency spent.
func Points(sale billing.Bill) int {
	return sale.Total() / 100
}

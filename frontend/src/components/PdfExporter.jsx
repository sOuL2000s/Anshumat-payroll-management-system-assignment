import React from 'react';
import html2canvas from 'html2canvas';
import { jsPDF } from 'jspdf';
import Button from './Button';

function PdfExporter({ elementId, fileName, children }) {
  const generatePdf = async () => {
    const input = document.getElementById(elementId);
    if (!input) {
      console.error(`Element with ID "${elementId}" not found.`);
      return;
    }

    // Temporarily append the hidden content to the body to render it for html2canvas
    const tempContainer = document.createElement('div');
    tempContainer.style.position = 'absolute';
    tempContainer.style.left = '-9999px'; // Render off-screen
    document.body.appendChild(tempContainer);
    tempContainer.appendChild(input.cloneNode(true)); // Clone to avoid removing original

    try {
      const canvas = await html2canvas(tempContainer, {
        scale: 2, // Improve quality
        useCORS: true, // If you have images from other origins
        logging: true,
      });

      const imgData = canvas.toDataURL('image/png');
      const pdf = new jsPDF('p', 'mm', 'a4');
      const imgWidth = 210; // A4 width in mm
      const pageHeight = 297; // A4 height in mm
      const imgHeight = canvas.height * imgWidth / canvas.width;
      let heightLeft = imgHeight;

      let position = 0;

      pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
      heightLeft -= pageHeight;

      while (heightLeft >= 0) {
        position = heightLeft - imgHeight;
        pdf.addPage();
        pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
        heightLeft -= pageHeight;
      }

      pdf.save(fileName);
      toast.success(`${fileName} downloaded successfully!`);
    } catch (error) {
      toast.error(`Failed to download ${fileName}.`);
      console.error("Error generating PDF:", error);
    } finally {
      // Clean up the temporary container
      document.body.removeChild(tempContainer);
    }
  };

  return (
    <>
      {children && React.cloneElement(children, { onClick: generatePdf })}
      {/* The actual content to be exported is handled by its presence in the DOM with the elementId */}
      {/* For this specific setup, the `_hiddenContent` from Dashboard.jsx will render into a temporary off-screen div */}
    </>
  );
}

export default PdfExporter;